package io.github.dndlr56.briefing.data.local

import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import io.github.dndlr56.briefing.data.model.BriefingChannel
import io.github.dndlr56.briefing.data.model.Episode
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray

interface EpisodeStore {
  suspend fun getAllEpisodes(): List<Episode>

  suspend fun upsertFeedEpisodes(channel: BriefingChannel, incoming: List<Episode>)

  suspend fun updatePlaybackProgress(
      guid: String,
      positionSec: Int,
      isCompleted: Boolean,
      lastPlayedAt: Long
  )

  suspend fun setBookmarked(guid: String, bookmarked: Boolean)

  suspend fun setOfflineFiles(
      guid: String,
      mp3Path: String,
      htmlPath: String,
      transcriptPath: String = ""
  )

  suspend fun clearAllOfflineFiles()
}

class BriefingDatabase(context: Context) :
    SQLiteOpenHelper(context.applicationContext, DB_NAME, null, DB_VERSION), EpisodeStore {

  override fun onCreate(db: SQLiteDatabase) {
    db.execSQL(
        """
        CREATE TABLE $TABLE_EPISODES (
          guid TEXT PRIMARY KEY,
          channel TEXT NOT NULL,
          date_slug TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL,
          subtitle TEXT NOT NULL DEFAULT '',
          theme_id TEXT NOT NULL DEFAULT '',
          theme_label TEXT NOT NULL DEFAULT '',
          sub_subject_kr TEXT NOT NULL DEFAULT '',
          dialogue_cast_summary TEXT NOT NULL DEFAULT '',
          published_iso TEXT NOT NULL DEFAULT '',
          mp3_url TEXT NOT NULL DEFAULT '',
          article_url TEXT NOT NULL DEFAULT '',
          transcript_url TEXT NOT NULL DEFAULT '',
          file_size_bytes INTEGER NOT NULL DEFAULT 0,
          duration_seconds INTEGER NOT NULL DEFAULT 0,
          summary_plain TEXT NOT NULL DEFAULT '',
          description_html TEXT NOT NULL DEFAULT '',
          wos_editions_json TEXT NOT NULL DEFAULT '[]',
          source_urls_json TEXT NOT NULL DEFAULT '[]',
          playback_position_sec INTEGER NOT NULL DEFAULT 0,
          is_completed INTEGER NOT NULL DEFAULT 0,
          is_bookmarked INTEGER NOT NULL DEFAULT 0,
          local_mp3_path TEXT NOT NULL DEFAULT '',
          local_html_path TEXT NOT NULL DEFAULT '',
          local_transcript_path TEXT NOT NULL DEFAULT '',
          last_played_at INTEGER NOT NULL DEFAULT 0
        )
        """.trimIndent()
    )
  }

  override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
    if (oldVersion < 2) {
      db.execSQL("ALTER TABLE $TABLE_EPISODES ADD COLUMN transcript_url TEXT NOT NULL DEFAULT ''")
      db.execSQL("ALTER TABLE $TABLE_EPISODES ADD COLUMN local_transcript_path TEXT NOT NULL DEFAULT ''")
    }
  }

  override suspend fun getAllEpisodes(): List<Episode> =
      withContext(Dispatchers.IO) {
        val result = mutableListOf<Episode>()
        readableDatabase.rawQuery(
                "SELECT * FROM $TABLE_EPISODES ORDER BY published_iso DESC, date_slug DESC",
                null
            )
            .use { cursor ->
              while (cursor.moveToNext()) {
                result += cursor.toEpisode()
              }
            }
        result
      }

  override suspend fun upsertFeedEpisodes(channel: BriefingChannel, incoming: List<Episode>) =
      withContext(Dispatchers.IO) {
        val db = writableDatabase
        val existingByGuid = mutableMapOf<String, LocalStateRow>()
        db.rawQuery(
                "SELECT guid, playback_position_sec, is_completed, is_bookmarked, local_mp3_path, local_html_path, local_transcript_path, last_played_at FROM $TABLE_EPISODES WHERE channel = ?",
                arrayOf(channel.name)
            )
            .use { cursor ->
              while (cursor.moveToNext()) {
                val guid = cursor.getString(0)
                existingByGuid[guid] =
                    LocalStateRow(
                        playbackPositionSec = cursor.getInt(1),
                        isCompleted = cursor.getInt(2) != 0,
                        isBookmarked = cursor.getInt(3) != 0,
                        localMp3Path = cursor.getString(4).orEmpty(),
                        localHtmlPath = cursor.getString(5).orEmpty(),
                        localTranscriptPath = cursor.getString(6).orEmpty(),
                        lastPlayedAt = cursor.getLong(7)
                    )
              }
            }

        db.beginTransaction()
        try {
          for (ep in incoming) {
            val prev = existingByGuid[ep.guid]
            val mp3Path =
                prev?.localMp3Path?.takeIf { it.isNotBlank() && File(it).exists() }.orEmpty()
            val htmlPath =
                prev?.localHtmlPath?.takeIf { it.isNotBlank() && File(it).exists() }.orEmpty()
            val txPath =
                prev?.localTranscriptPath?.takeIf { it.isNotBlank() && File(it).exists() }.orEmpty()

            val values =
                ContentValues().apply {
                  put("guid", ep.guid)
                  put("channel", channel.name)
                  put("date_slug", ep.dateSlug)
                  put("title", ep.title)
                  put("subtitle", ep.subtitle)
                  put("theme_id", ep.themeId)
                  put("theme_label", ep.themeLabel)
                  put("sub_subject_kr", ep.subSubjectKr)
                  put("dialogue_cast_summary", ep.dialogueCastSummary)
                  put("published_iso", ep.publishedIso)
                  put("mp3_url", ep.mp3Url)
                  put("article_url", ep.articleUrl)
                  put("transcript_url", ep.transcriptUrl)
                  put("file_size_bytes", ep.fileSizeBytes)
                  put("duration_seconds", ep.durationSeconds)
                  put("summary_plain", ep.summaryPlain)
                  put("description_html", ep.descriptionHtml)
                  put("wos_editions_json", JSONArray(ep.wosEditions).toString())
                  put("source_urls_json", JSONArray(ep.sourceUrls).toString())
                  put("playback_position_sec", prev?.playbackPositionSec ?: ep.playbackPositionSec)
                  put("is_completed", if (prev?.isCompleted ?: ep.isCompleted) 1 else 0)
                  put("is_bookmarked", if (prev?.isBookmarked ?: ep.isBookmarked) 1 else 0)
                  put("local_mp3_path", mp3Path)
                  put("local_html_path", htmlPath)
                  put("local_transcript_path", txPath)
                  put("last_played_at", prev?.lastPlayedAt ?: ep.lastPlayedAt)
                }
            db.insertWithOnConflict(TABLE_EPISODES, null, values, SQLiteDatabase.CONFLICT_REPLACE)
          }
          db.setTransactionSuccessful()
        } finally {
          db.endTransaction()
        }
      }

  override suspend fun updatePlaybackProgress(
      guid: String,
      positionSec: Int,
      isCompleted: Boolean,
      lastPlayedAt: Long
  ) {
    withContext(Dispatchers.IO) {
      val values =
          ContentValues().apply {
            put("playback_position_sec", positionSec.coerceAtLeast(0))
            put("is_completed", if (isCompleted) 1 else 0)
            put("last_played_at", lastPlayedAt)
          }
      writableDatabase.update(TABLE_EPISODES, values, "guid = ?", arrayOf(guid))
    }
  }

  override suspend fun setBookmarked(guid: String, bookmarked: Boolean) {
    withContext(Dispatchers.IO) {
      val values = ContentValues().apply { put("is_bookmarked", if (bookmarked) 1 else 0) }
      writableDatabase.update(TABLE_EPISODES, values, "guid = ?", arrayOf(guid))
    }
  }

  override suspend fun setOfflineFiles(
      guid: String,
      mp3Path: String,
      htmlPath: String,
      transcriptPath: String
  ) {
    withContext(Dispatchers.IO) {
      val values =
          ContentValues().apply {
            put("local_mp3_path", mp3Path)
            put("local_html_path", htmlPath)
            put("local_transcript_path", transcriptPath)
          }
      writableDatabase.update(TABLE_EPISODES, values, "guid = ?", arrayOf(guid))
    }
  }

  override suspend fun clearAllOfflineFiles() {
    withContext(Dispatchers.IO) {
      val values =
          ContentValues().apply {
            put("local_mp3_path", "")
            put("local_html_path", "")
            put("local_transcript_path", "")
          }
      writableDatabase.update(TABLE_EPISODES, values, null, null)
    }
  }

  private fun Cursor.toEpisode(): Episode {
    val channelStr = getString(getColumnIndexOrThrow("channel"))
    val channel =
        BriefingChannel.entries.firstOrNull { it.name == channelStr } ?: BriefingChannel.MORNING
    val localMp3 = getString(getColumnIndexOrThrow("local_mp3_path")).orEmpty()
    val localHtml = getString(getColumnIndexOrThrow("local_html_path")).orEmpty()
    val localTx = getString(getColumnIndexOrThrow("local_transcript_path")).orEmpty()
    val mp3Exists = localMp3.isNotBlank() && File(localMp3).exists()
    val htmlExists = localHtml.isNotBlank() && File(localHtml).exists()
    val txExists = localTx.isNotBlank() && File(localTx).exists()

    return Episode(
        guid = getString(getColumnIndexOrThrow("guid")),
        channel = channel,
        dateSlug = getString(getColumnIndexOrThrow("date_slug")).orEmpty(),
        title = getString(getColumnIndexOrThrow("title")).orEmpty(),
        subtitle = getString(getColumnIndexOrThrow("subtitle")).orEmpty(),
        themeId = getString(getColumnIndexOrThrow("theme_id")).orEmpty(),
        themeLabel = getString(getColumnIndexOrThrow("theme_label")).orEmpty(),
        subSubjectKr = getString(getColumnIndexOrThrow("sub_subject_kr")).orEmpty(),
        dialogueCastSummary = getString(getColumnIndexOrThrow("dialogue_cast_summary")).orEmpty(),
        publishedIso = getString(getColumnIndexOrThrow("published_iso")).orEmpty(),
        mp3Url = getString(getColumnIndexOrThrow("mp3_url")).orEmpty(),
        articleUrl = getString(getColumnIndexOrThrow("article_url")).orEmpty(),
        transcriptUrl = getString(getColumnIndexOrThrow("transcript_url")).orEmpty(),
        fileSizeBytes = getLong(getColumnIndexOrThrow("file_size_bytes")),
        durationSeconds = getInt(getColumnIndexOrThrow("duration_seconds")),
        summaryPlain = getString(getColumnIndexOrThrow("summary_plain")).orEmpty(),
        descriptionHtml = getString(getColumnIndexOrThrow("description_html")).orEmpty(),
        wosEditions = decodeJsonStringList(getString(getColumnIndexOrThrow("wos_editions_json"))),
        sourceUrls = decodeJsonStringList(getString(getColumnIndexOrThrow("source_urls_json"))),
        playbackPositionSec = getInt(getColumnIndexOrThrow("playback_position_sec")),
        isCompleted = getInt(getColumnIndexOrThrow("is_completed")) != 0,
        isBookmarked = getInt(getColumnIndexOrThrow("is_bookmarked")) != 0,
        isDownloaded = mp3Exists,
        localMp3Path = if (mp3Exists) localMp3 else "",
        localHtmlPath = if (htmlExists) localHtml else "",
        localTranscriptPath = if (txExists) localTx else "",
        lastPlayedAt = getLong(getColumnIndexOrThrow("last_played_at"))
    )
  }

  private fun decodeJsonStringList(raw: String?): List<String> {
    if (raw.isNullOrBlank()) return emptyList()
    return runCatching {
          val arr = JSONArray(raw)
          List(arr.length()) { idx -> arr.optString(idx) }.filter { it.isNotBlank() }
        }
        .getOrDefault(emptyList())
  }

  private data class LocalStateRow(
      val playbackPositionSec: Int,
      val isCompleted: Boolean,
      val isBookmarked: Boolean,
      val localMp3Path: String,
      val localHtmlPath: String,
      val localTranscriptPath: String,
      val lastPlayedAt: Long
  )

  companion object {
    private const val DB_NAME = "briefing.db"
    private const val DB_VERSION = 2
    private const val TABLE_EPISODES = "episodes"
  }
}
