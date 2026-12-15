package io.github.dndlr56.briefing.ui

import android.content.Intent
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import io.github.dndlr56.briefing.data.local.SettingsStoreApi
import io.github.dndlr56.briefing.data.remote.ErrorContext
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import io.github.dndlr56.briefing.data.update.AppUpdateGateway
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AppUpdateUiState(
    val appVersionName: String = "1.0.0",
    val availableUpdate: AppUpdateRelease? = null,
    val showUpdateDialog: Boolean = false,
    val isCheckingUpdate: Boolean = false,
    val downloadProgress: Float? = null,
    val downloadedBytes: Long = 0L,
    val totalBytes: Long = 0L,
    val downloadedApkPath: String? = null,
    val needsInstallPermission: Boolean = false,
    val errorMessage: String? = null
)

class AppUpdateViewModel(
    private val updateManager: AppUpdateGateway,
    private val settingsStore: SettingsStoreApi,
    autoCheckOnInit: Boolean = true
) : ViewModel() {
  private var updateCheckJob: Job? = null
  private var updateDownloadJob: Job? = null

  private val _uiState =
      MutableStateFlow(
          AppUpdateUiState(
              appVersionName = updateManager.getInstalledVersionName()
          )
      )
  val uiState: StateFlow<AppUpdateUiState> = _uiState.asStateFlow()

  init {
    if (autoCheckOnInit) {
      checkForUpdates(manual = false)
    }
  }

  fun checkForUpdates(manual: Boolean, onBanner: (String) -> Unit = {}) {
    if (updateCheckJob?.isActive == true) return
    updateCheckJob =
        viewModelScope.launch {
          _uiState.update { it.copy(isCheckingUpdate = true) }
          try {
            val release = updateManager.checkForUpdate()
            if (release != null) {
              val dismissedTag = settingsStore.current().dismissedUpdateTag
              val shouldPopup = manual || release.tagName != dismissedTag
              _uiState.update {
                it.copy(
                    isCheckingUpdate = false,
                    availableUpdate = release,
                    showUpdateDialog = shouldPopup || it.showUpdateDialog,
                    errorMessage = null
                )
              }
            } else {
              _uiState.update {
                it.copy(
                    isCheckingUpdate = false,
                    availableUpdate = null,
                    showUpdateDialog = false
                )
              }
              if (manual) {
                onBanner("이미 최신 버전입니다 (v${updateManager.getInstalledVersionName()})")
              }
            }
          } catch (e: CancellationException) {
            throw e
          } catch (e: Exception) {
            _uiState.update { it.copy(isCheckingUpdate = false) }
            if (manual) {
              onBanner("업데이트 확인 실패: ${ErrorMessageMapper.toUserMessage(e, ErrorContext.APP_UPDATE)}")
            }
          }
        }
  }

  fun dismissUpdateDialog(rememberDismissal: Boolean) {
    updateDownloadJob?.cancel()
    updateDownloadJob = null
    val currentTag = _uiState.value.availableUpdate?.tagName
    if (rememberDismissal && !currentTag.isNullOrBlank()) {
      settingsStore.setDismissedUpdateTag(currentTag)
    }
    _uiState.update {
      it.copy(
          showUpdateDialog = false,
          downloadProgress = null,
          downloadedBytes = 0L,
          totalBytes = 0L,
          needsInstallPermission = false,
          errorMessage = null
      )
    }
  }

  fun startUpdateDownload(onReadyToInstall: (File) -> Unit) {
    val release = _uiState.value.availableUpdate ?: return
    if (updateDownloadJob?.isActive == true) return

    val existingPath = _uiState.value.downloadedApkPath
    if (!existingPath.isNullOrBlank()) {
      val existingFile = File(existingPath)
      if (existingFile.exists() && existingFile.length() > 0L) {
        if (updateManager.canRequestPackageInstalls()) {
          _uiState.update {
            it.copy(needsInstallPermission = false, errorMessage = null)
          }
          onReadyToInstall(existingFile)
        } else {
          _uiState.update {
            it.copy(needsInstallPermission = true, errorMessage = null)
          }
        }
        return
      }
    }

    updateDownloadJob =
        viewModelScope.launch {
          _uiState.update {
            it.copy(
                downloadProgress = 0f,
                downloadedBytes = 0L,
                totalBytes = release.apkSizeBytes,
                needsInstallPermission = false,
                errorMessage = null
            )
          }
          try {
            val apkFile =
                updateManager.downloadAndVerifyApk(release) { downloaded, total ->
                  val progress =
                      if (total > 0L) {
                        (downloaded.toFloat() / total.toFloat()).coerceIn(0f, 1f)
                      } else {
                        0f
                      }
                  _uiState.update {
                    it.copy(
                        downloadProgress = progress,
                        downloadedBytes = downloaded,
                        totalBytes = total
                    )
                  }
                }
            val canInstall = updateManager.canRequestPackageInstalls()
            _uiState.update {
              it.copy(
                  downloadProgress = null,
                  downloadedApkPath = apkFile.absolutePath,
                  needsInstallPermission = !canInstall,
                  errorMessage = null
              )
            }
            if (canInstall) {
              onReadyToInstall(apkFile)
            }
          } catch (e: CancellationException) {
            throw e
          } catch (e: Exception) {
            _uiState.update {
              it.copy(
                  downloadProgress = null,
                  errorMessage = ErrorMessageMapper.toUserMessage(e, ErrorContext.APP_UPDATE)
              )
            }
          }
        }
  }

  fun onInstallPermissionReturned(onReadyToInstall: (File) -> Unit) {
    val path = _uiState.value.downloadedApkPath ?: return
    val file = File(path)
    if (file.exists() && updateManager.canRequestPackageInstalls()) {
      _uiState.update { it.copy(needsInstallPermission = false, errorMessage = null) }
      onReadyToInstall(file)
    }
  }

  fun buildUnknownSourcesIntent(): Intent = updateManager.buildUnknownSourcesIntent()

  fun buildInstallApkIntent(file: File): Intent = updateManager.buildInstallApkIntent(file)
}
