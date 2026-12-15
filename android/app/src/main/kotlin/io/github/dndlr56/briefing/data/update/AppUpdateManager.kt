package io.github.dndlr56.briefing.data.update

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import io.github.dndlr56.briefing.data.remote.HttpStatusException
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.MessageDigest
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request

interface AppUpdateGateway {
  fun getInstalledVersionName(): String

  suspend fun checkForUpdate(
      repoSlug: String = AppUpdateParser.DEFAULT_GITHUB_REPO
  ): AppUpdateRelease?

  suspend fun downloadAndVerifyApk(
      release: AppUpdateRelease,
      onProgress: (downloadedBytes: Long, totalBytes: Long) -> Unit
  ): File

  fun canRequestPackageInstalls(): Boolean

  fun buildUnknownSourcesIntent(): Intent

  fun buildInstallApkIntent(apkFile: File): Intent
}

class AppUpdateManager(
    context: Context,
    private val client: OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .followRedirects(true)
            .build()
) : AppUpdateGateway {
  private val appContext = context.applicationContext

  override fun getInstalledVersionName(): String {
    val pkgInfo =
        runCatching {
          if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            appContext.packageManager.getPackageInfo(
                appContext.packageName,
                PackageManager.PackageInfoFlags.of(0L)
            )
          } else {
            @Suppress("DEPRECATION")
            appContext.packageManager.getPackageInfo(appContext.packageName, 0)
          }
        }.getOrNull()
    return pkgInfo?.versionName?.takeIf { it.isNotBlank() } ?: "1.0.0"
  }

  override suspend fun checkForUpdate(
      repoSlug: String
  ): AppUpdateRelease? {
    val url = "https://api.github.com/repos/$repoSlug/releases/latest"
    val rawJson = fetchText(url)
    val release = AppUpdateParser.parseLatestRelease(rawJson) ?: return null
    val installed = getInstalledVersionName()
    return if (AppUpdateParser.isNewerVersion(installed, release.tagName)) release else null
  }

  override suspend fun downloadAndVerifyApk(
      release: AppUpdateRelease,
      onProgress: (downloadedBytes: Long, totalBytes: Long) -> Unit
  ): File =
      withContext(Dispatchers.IO) {
        val updatesDir = File(appContext.cacheDir, "updates").apply { mkdirs() }
        updatesDir.listFiles()?.forEach { it.delete() }

        val safeName =
            release.apkFileName.replace(Regex("[^a-zA-Z0-9._-]"), "_").ifBlank {
              "Briefing-${release.versionName}.apk"
            }
        val partFile = File(updatesDir, "$safeName.part")
        val finalFile = File(updatesDir, safeName)

        try {
          val request =
              Request.Builder()
                  .url(release.apkUrl)
                  .header("Accept", "application/octet-stream")
                  .header("User-Agent", "Briefing-Android")
                  .get()
                  .build()

          val actualSha256 =
              client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                  throw HttpStatusException(
                      response.code,
                      release.apkUrl,
                      "HTTP ${response.code} downloading ${release.apkFileName}"
                  )
                }
                val body = response.body ?: throw IOException("Empty APK response body")
                val headerLen = body.contentLength()
                val totalBytes = if (headerLen > 0L) headerLen else release.apkSizeBytes

                val digest = MessageDigest.getInstance("SHA-256")
                val buffer = ByteArray(16 * 1024)
                var downloaded = 0L
                var lastReportMs = 0L

                body.byteStream().use { input ->
                  FileOutputStream(partFile).use { output ->
                    while (true) {
                      ensureActive()
                      val read = input.read(buffer)
                      if (read == -1) break
                      output.write(buffer, 0, read)
                      digest.update(buffer, 0, read)
                      downloaded += read
                      val now = System.currentTimeMillis()
                      if (now - lastReportMs >= 100L) {
                        lastReportMs = now
                        onProgress(downloaded, totalBytes)
                      }
                    }
                    output.flush()
                  }
                }
                onProgress(downloaded, maxOf(totalBytes, downloaded))
                digest.digest().joinToString("") { "%02x".format(it) }
              }

          if (release.checksumUrl.isNotBlank()) {
            val checksumText = runCatching { fetchText(release.checksumUrl) }.getOrNull()
            val expectedSha256 =
                checksumText?.let { AppUpdateParser.extractSha256ForFile(it, release.apkFileName) }
            if (expectedSha256 != null && !expectedSha256.equals(actualSha256, ignoreCase = true)) {
              throw IOException("다운로드 파일 무결성 검증에 실패했습니다. 다시 시도해 주세요.")
            }
          }

          if (finalFile.exists()) {
            finalFile.delete()
          }
          if (!partFile.renameTo(finalFile)) {
            throw IOException("다운로드된 설치 파일을 준비하지 못했습니다.")
          }
          finalFile
        } catch (t: Throwable) {
          partFile.delete()
          throw t
        }
      }

  override fun canRequestPackageInstalls(): Boolean {
    return appContext.packageManager.canRequestPackageInstalls()
  }

  override fun buildUnknownSourcesIntent(): Intent {
    return Intent(
            Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
            Uri.parse("package:${appContext.packageName}")
        )
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
  }

  override fun buildInstallApkIntent(apkFile: File): Intent {
    val contentUri =
        FileProvider.getUriForFile(
            appContext,
            "${appContext.packageName}.fileprovider",
            apkFile
        )
    return Intent(Intent.ACTION_VIEW).apply {
      setDataAndType(contentUri, "application/vnd.android.package-archive")
      addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
    }
  }

  private suspend fun fetchText(url: String): String =
      withContext(Dispatchers.IO) {
        val request =
            Request.Builder()
                .url(url)
                .header("Accept", "application/vnd.github+json")
                .header("User-Agent", "Briefing-Android")
                .get()
                .build()
        client.newCall(request).execute().use { response ->
          if (!response.isSuccessful) {
            throw HttpStatusException(response.code, url, "HTTP ${response.code} fetching $url")
          }
          response.body?.string() ?: throw IOException("Empty response body from $url")
        }
      }
}
