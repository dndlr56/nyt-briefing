package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.update.AppUpdateParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AppUpdateParserTest {
  @Test
  fun isNewerVersion_comparesNumericComponentsProperly() {
    assertTrue(AppUpdateParser.isNewerVersion("1.0.0", "v1.1.0"))
    assertTrue(AppUpdateParser.isNewerVersion("1.0.2", "v1.0.10"))
    assertTrue(AppUpdateParser.isNewerVersion("1.9.9", "2.0.0"))
    assertFalse(AppUpdateParser.isNewerVersion("1.1.0", "v1.1.0"))
    assertFalse(AppUpdateParser.isNewerVersion("1.2.0", "v1.1.5"))
    assertFalse(AppUpdateParser.isNewerVersion("1.1.0", "invalid"))
  }

  @Test
  fun parseLatestRelease_parsesApkChecksumAndKoreanNotes() {
    val json =
        """
        {
          "tag_name": "v1.1.0",
          "name": "Briefing v1.1.0",
          "draft": false,
          "prerelease": false,
          "html_url": "https://github.com/dndlr56/nyt-briefing/releases/tag/v1.1.0",
          "body": "## 이번 버전에서 바뀐 점\n- **하단 재생바 닫기**: X 버튼이나 스와이프로 바로 종료할 수 있어요.\n- `Deep Dive` 화면의 중복 제목을 줄여 본문 공간을 넓혔어요.\n\n**Full Changelog**: https://github.com/dndlr56/nyt-briefing/compare/v1.0.0...v1.1.0",
          "assets": [
            {
              "name": "SHA256SUMS.txt",
              "size": 128,
              "browser_download_url": "https://example.com/SHA256SUMS.txt"
            },
            {
              "name": "Briefing-v1.1.0.apk",
              "size": 14500000,
              "browser_download_url": "https://example.com/Briefing-v1.1.0.apk"
            }
          ]
        }
        """.trimIndent()

    val release = AppUpdateParser.parseLatestRelease(json)
    assertNotNull(release)
    assertEquals("v1.1.0", release!!.tagName)
    assertEquals("1.1.0", release.versionName)
    assertEquals("Briefing-v1.1.0.apk", release.apkFileName)
    assertEquals("https://example.com/Briefing-v1.1.0.apk", release.apkUrl)
    assertEquals("https://example.com/SHA256SUMS.txt", release.checksumUrl)
    assertEquals(14_500_000L, release.apkSizeBytes)
    assertEquals(
        listOf(
            "하단 재생바 닫기: X 버튼이나 스와이프로 바로 종료할 수 있어요.",
            "Deep Dive 화면의 중복 제목을 줄여 본문 공간을 넓혔어요."
        ),
        release.highlights
    )
  }

  @Test
  fun parseLatestRelease_ignoresDraftPrereleaseOrMissingApk() {
    val draftJson =
        """{"tag_name":"v1.1.0","draft":true,"assets":[{"name":"Briefing.apk","browser_download_url":"https://x/a.apk"}]}"""
    assertNull(AppUpdateParser.parseLatestRelease(draftJson))

    val noApkJson =
        """{"tag_name":"v1.1.0","draft":false,"prerelease":false,"assets":[{"name":"SHA256SUMS.txt","browser_download_url":"https://x/s.txt"}]}"""
    assertNull(AppUpdateParser.parseLatestRelease(noApkJson))
  }

  @Test
  fun extractSha256ForFile_handlesStandardAndBinaryFormats() {
    val hashA = "a".repeat(64)
    val hashB = "B".repeat(64)
    val checksums =
        """
        $hashA  Briefing-v1.1.0.apk
        $hashB *other-file.zip
        """.trimIndent()

    assertEquals(hashA, AppUpdateParser.extractSha256ForFile(checksums, "Briefing-v1.1.0.apk"))
    assertEquals("b".repeat(64), AppUpdateParser.extractSha256ForFile(checksums, "other-file.zip"))
    assertNull(AppUpdateParser.extractSha256ForFile(checksums, "missing.apk"))
  }
}
