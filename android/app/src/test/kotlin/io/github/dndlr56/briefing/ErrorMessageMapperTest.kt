package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.remote.ErrorContext
import io.github.dndlr56.briefing.data.remote.ErrorMessageMapper
import io.github.dndlr56.briefing.data.remote.HttpStatusException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ErrorMessageMapperTest {
  @Test
  fun networkExceptions_returnFriendlyKoreanMessagesWithoutEnglishLeak() {
    val unknownHost = UnknownHostException("Unable to resolve host \"dndlr56.github.io\"")
    val connectEx = ConnectException("Failed to connect to /185.199.108.153:443")

    val feedMsg = ErrorMessageMapper.toUserMessage(unknownHost, ErrorContext.FEED_SYNC)
    assertTrue(feedMsg.contains("인터넷 연결"))
    assertFalse(feedMsg.contains("Unable to resolve", ignoreCase = true))

    val dlMsg = ErrorMessageMapper.toUserMessage(connectEx, ErrorContext.EPISODE_DOWNLOAD)
    assertTrue(dlMsg.contains("인터넷 연결"))
    assertTrue(dlMsg.contains("다운로드"))

    val txMsg = ErrorMessageMapper.toUserMessage(unknownHost, ErrorContext.TRANSCRIPT_LOAD)
    assertTrue(txMsg.contains("대본"))
    assertTrue(txMsg.contains("인터넷"))

    val updateMsg = ErrorMessageMapper.toUserMessage(unknownHost, ErrorContext.APP_UPDATE)
    assertTrue(updateMsg.contains("업데이트"))
  }

  @Test
  fun timeoutAndSslExceptions_returnSpecificKoreanMessages() {
    val timeoutMsg =
        ErrorMessageMapper.toUserMessage(
            SocketTimeoutException("Read timed out"),
            ErrorContext.EPISODE_DOWNLOAD
        )
    assertTrue(timeoutMsg.contains("지연"))

    val sslMsg =
        ErrorMessageMapper.toUserMessage(
            SSLException("Handshake failed"),
            ErrorContext.FEED_SYNC
        )
    assertTrue(sslMsg.contains("보안 연결"))
  }

  @Test
  fun http404And5xx_mapDifferentlyByContext() {
    val notFound = HttpStatusException(404, "https://example.com/test.mp3")

    assertTrue(
        ErrorMessageMapper.toUserMessage(notFound, ErrorContext.EPISODE_DOWNLOAD)
            .contains("보관 기간")
    )
    assertTrue(
        ErrorMessageMapper.toUserMessage(notFound, ErrorContext.TRANSCRIPT_LOAD)
            .contains("보관 기간")
    )
    assertTrue(
        ErrorMessageMapper.toUserMessage(notFound, ErrorContext.FEED_SYNC)
            .contains("피드 주소")
    )
    assertTrue(
        ErrorMessageMapper.toUserMessage(notFound, ErrorContext.APP_UPDATE)
            .contains("설치 파일")
    )

    val serverErr = HttpStatusException(503, "https://example.com/feed")
    assertTrue(
        ErrorMessageMapper.toUserMessage(serverErr, ErrorContext.FEED_SYNC)
            .contains("잠시 후 다시 시도")
    )
  }

  @Test
  fun koreanBusinessErrorsPassThroughWhileRawEnglishFallsBackCleanly() {
    val koreanErr = IOException("오디오 URL이 비어 있습니다.")
    assertEquals(
        "오디오 URL이 비어 있습니다.",
        ErrorMessageMapper.toUserMessage(koreanErr, ErrorContext.EPISODE_DOWNLOAD)
    )

    val englishErr = RuntimeException("Unexpected end of stream")
    val mapped = ErrorMessageMapper.toUserMessage(englishErr, ErrorContext.EPISODE_DOWNLOAD)
    assertFalse(mapped.contains("Unexpected end of stream"))
    assertTrue(mapped.contains("오프라인 저장"))
  }

  @Test
  fun playbackErrorMapper_handles404_5xx_network_timeout_and_localFile() {
    assertTrue(
        ErrorMessageMapper.toPlaybackErrorMessage(
                httpStatusCode = 404,
                isNetworkFailed = false,
                isNetworkTimeout = false,
                isFileNotFound = false,
                cause = null
            )
            .contains("보관 기간")
    )
    assertTrue(
        ErrorMessageMapper.toPlaybackErrorMessage(
                httpStatusCode = 502,
                isNetworkFailed = false,
                isNetworkTimeout = false,
                isFileNotFound = false,
                cause = null
            )
            .contains("불안정")
    )
    assertTrue(
        ErrorMessageMapper.toPlaybackErrorMessage(
                httpStatusCode = null,
                isNetworkFailed = true,
                isNetworkTimeout = false,
                isFileNotFound = false,
                cause = null
            )
            .contains("인터넷 연결")
    )
    assertTrue(
        ErrorMessageMapper.toPlaybackErrorMessage(
                httpStatusCode = null,
                isNetworkFailed = false,
                isNetworkTimeout = true,
                isFileNotFound = false,
                cause = null
            )
            .contains("지연")
    )
    assertTrue(
        ErrorMessageMapper.toPlaybackErrorMessage(
                httpStatusCode = null,
                isNetworkFailed = false,
                isNetworkTimeout = false,
                isFileNotFound = true,
                cause = null
            )
            .contains("다시 다운로드")
    )
  }
}
