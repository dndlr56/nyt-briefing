package io.github.dndlr56.briefing.player

import android.content.ComponentName
import android.content.Context
import android.net.Uri
import androidx.core.content.ContextCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.datasource.HttpDataSource
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import io.github.dndlr56.briefing.core.isEpisodeCompleted
import io.github.dndlr56.briefing.data.model.Episode
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

data class PlaybackSnapshot(
    val activeGuid: String? = null,
    val isPlaying: Boolean = false,
    val isBuffering: Boolean = false,
    val positionSec: Int = 0,
    val durationSec: Int = 0,
    val speed: Float = 1.0f
)

interface PlaybackController {
  val snapshot: StateFlow<PlaybackSnapshot>

  fun playEpisode(episode: Episode, startPositionSec: Int, speed: Float)

  fun togglePlayPause()

  fun seekToSeconds(positionSec: Int)

  fun skipBySeconds(deltaSec: Int)

  fun setPlaybackSpeed(speed: Float)

  fun stopAndClear()

  fun release()
}

class BriefingPlayerController(
    context: Context,
    private val onProgressPersist: suspend (guid: String, positionSec: Int, isCompleted: Boolean) -> Unit,
    private val onPlaybackError: (String) -> Unit = {}
) : PlaybackController {
  private val appContext = context.applicationContext
  private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
  private val controllerMutex = Mutex()

  private var mediaController: MediaController? = null
  private var pollingJob: Job? = null
  private var lastPersistedSec: Int = -1
  private var knownEpisodeDurationSec: Int = 0

  private val _snapshot = MutableStateFlow(PlaybackSnapshot())
  override val snapshot: StateFlow<PlaybackSnapshot> = _snapshot.asStateFlow()

  private val playerListener =
      object : Player.Listener {
        override fun onIsPlayingChanged(isPlaying: Boolean) {
          syncSnapshotFromController()
          if (isPlaying) {
            startPolling()
          } else {
            persistCurrentPositionNow(force = true)
          }
        }

        override fun onPlaybackStateChanged(playbackState: Int) {
          syncSnapshotFromController()
          if (playbackState == Player.STATE_ENDED) {
            val guid = _snapshot.value.activeGuid ?: return
            val totalSec = resolveDurationSec()
            _snapshot.update { it.copy(isPlaying = false, positionSec = totalSec) }
            scope.launch { onProgressPersist(guid, totalSec, true) }
          }
        }

        override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {
          syncSnapshotFromController()
        }

        override fun onPlayerError(error: PlaybackException) {
          pollingJob?.cancel()
          _snapshot.update { it.copy(isPlaying = false, isBuffering = false) }
          val httpCode =
              generateSequence<Throwable>(error) { it.cause }
                  .take(8)
                  .filterIsInstance<HttpDataSource.InvalidResponseCodeException>()
                  .firstOrNull()
                  ?.responseCode
          val message =
              ErrorMessageMapper.toPlaybackErrorMessage(
                  httpStatusCode = httpCode,
                  isNetworkFailed =
                      error.errorCode == PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED,
                  isNetworkTimeout =
                      error.errorCode == PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT,
                  isFileNotFound =
                      error.errorCode == PlaybackException.ERROR_CODE_IO_FILE_NOT_FOUND,
                  cause = error
              )
          onPlaybackError(message)
        }
      }

  private suspend fun ensureController(): MediaController =
      controllerMutex.withLock {
        mediaController?.let { if (it.isConnected) return it }
        val sessionToken =
            SessionToken(appContext, ComponentName(appContext, BriefingPlaybackService::class.java))
        val future = MediaController.Builder(appContext, sessionToken).buildAsync()
        val controller =
            suspendCancellableCoroutine<MediaController> { cont ->
              future.addListener(
                  {
                    try {
                      cont.resume(future.get())
                    } catch (e: Exception) {
                      cont.resumeWithException(e)
                    }
                  },
                  ContextCompat.getMainExecutor(appContext)
              )
              cont.invokeOnCancellation { future.cancel(true) }
            }
        controller.addListener(playerListener)
        mediaController = controller
        controller
      }

  override fun playEpisode(episode: Episode, startPositionSec: Int, speed: Float) {
    scope.launch {
      val uri = resolvePlayableUri(episode)
      if (uri == null) {
        onPlaybackError("재생할 오디오 주소가 없습니다.")
        return@launch
      }
      val controller = ensureController()
      knownEpisodeDurationSec = episode.durationSeconds

      val metadata =
          MediaMetadata.Builder()
              .setTitle(episode.title)
              .setArtist(episode.channel.label)
              .setSubtitle(episode.subtitle.ifBlank { episode.dateSlug })
              .build()

      val mediaItem =
          MediaItem.Builder()
              .setMediaId(episode.guid)
              .setUri(uri)
              .setMediaMetadata(metadata)
              .build()

      val seekTargetSec = if (episode.isCompleted) 0 else startPositionSec.coerceAtLeast(0)
      lastPersistedSec = seekTargetSec

      _snapshot.update {
        it.copy(
            activeGuid = episode.guid,
            isBuffering = true,
            positionSec = seekTargetSec,
            durationSec = episode.durationSeconds,
            speed = speed
        )
      }

      controller.setMediaItem(mediaItem, seekTargetSec * 1000L)
      controller.setPlaybackSpeed(speed)
      controller.prepare()
      controller.play()
      startPolling()
    }
  }

  override fun togglePlayPause() {
    scope.launch {
      val controller = mediaController ?: return@launch
      if (controller.isPlaying) {
        controller.pause()
      } else {
        if (controller.playbackState == Player.STATE_ENDED) {
          controller.seekTo(0L)
        }
        controller.play()
      }
      syncSnapshotFromController()
    }
  }

  override fun seekToSeconds(positionSec: Int) {
    scope.launch {
      val controller = mediaController ?: return@launch
      val clampedMs = (positionSec.coerceAtLeast(0)) * 1000L
      controller.seekTo(clampedMs)
      syncSnapshotFromController()
      persistCurrentPositionNow(force = true)
    }
  }

  override fun skipBySeconds(deltaSec: Int) {
    val current = _snapshot.value.positionSec
    val maxSec = resolveDurationSec().takeIf { it > 0 } ?: Int.MAX_VALUE
    seekToSeconds((current + deltaSec).coerceIn(0, maxSec))
  }

  override fun setPlaybackSpeed(speed: Float) {
    scope.launch {
      _snapshot.update { it.copy(speed = speed) }
      mediaController?.setPlaybackSpeed(speed)
    }
  }

  override fun stopAndClear() {
    persistCurrentPositionNow(force = true)
    pollingJob?.cancel()
    pollingJob = null
    knownEpisodeDurationSec = 0
    lastPersistedSec = -1
    _snapshot.value = PlaybackSnapshot(speed = _snapshot.value.speed)
    scope.launch {
      mediaController?.let { controller ->
        controller.pause()
        controller.stop()
        controller.clearMediaItems()
      }
    }
  }

  private fun resolvePlayableUri(episode: Episode): Uri? {
    if (episode.localMp3Path.isNotBlank()) {
      val localFile = File(episode.localMp3Path)
      if (localFile.exists() && localFile.length() > 0L) {
        return Uri.fromFile(localFile)
      }
    }
    return episode.mp3Url.takeIf { it.isNotBlank() }?.let { Uri.parse(it) }
  }

  private fun resolveDurationSec(): Int {
    val controllerDurMs = mediaController?.duration ?: 0L
    val fromPlayer = if (controllerDurMs > 0L) (controllerDurMs / 1000L).toInt() else 0
    return maxOf(fromPlayer, knownEpisodeDurationSec)
  }

  private fun syncSnapshotFromController() {
    val controller = mediaController ?: return
    if (controller.mediaItemCount == 0 && controller.currentMediaItem == null) {
      _snapshot.update {
        it.copy(
            activeGuid = null,
            isPlaying = false,
            isBuffering = false,
            positionSec = 0,
            durationSec = 0
        )
      }
      return
    }
    val guid = controller.currentMediaItem?.mediaId ?: _snapshot.value.activeGuid
    val posSec = (controller.currentPosition / 1000L).toInt().coerceAtLeast(0)
    val durSec = resolveDurationSec()
    val buffering = controller.playbackState == Player.STATE_BUFFERING
    _snapshot.update {
      it.copy(
          activeGuid = guid,
          isPlaying = controller.isPlaying,
          isBuffering = buffering,
          positionSec = posSec,
          durationSec = durSec
      )
    }
  }

  private fun startPolling() {
    if (pollingJob?.isActive == true) return
    pollingJob =
        scope.launch {
          while (isActive) {
            val controller = mediaController
            if (controller != null) {
              syncSnapshotFromController()
              val snap = _snapshot.value
              val guid = snap.activeGuid
              if (guid != null && snap.isPlaying && kotlin.math.abs(snap.positionSec - lastPersistedSec) >= 3) {
                lastPersistedSec = snap.positionSec
                val completed = isEpisodeCompleted(snap.positionSec, snap.durationSec)
                onProgressPersist(guid, snap.positionSec, completed)
              }
              if (!controller.isPlaying && controller.playbackState != Player.STATE_BUFFERING) {
                break
              }
            } else {
              break
            }
            delay(1000L)
          }
        }
  }

  private fun persistCurrentPositionNow(force: Boolean) {
    val snap = _snapshot.value
    val guid = snap.activeGuid ?: return
    if (!force && kotlin.math.abs(snap.positionSec - lastPersistedSec) < 1) return
    lastPersistedSec = snap.positionSec
    val completed = isEpisodeCompleted(snap.positionSec, snap.durationSec)
    scope.launch { onProgressPersist(guid, snap.positionSec, completed) }
  }

  override fun release() {
    pollingJob?.cancel()
    mediaController?.let {
      it.removeListener(playerListener)
      it.release()
    }
    mediaController = null
    scope.cancel()
  }
}
