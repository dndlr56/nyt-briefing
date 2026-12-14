package io.github.dndlr56.briefing.data.remote

import java.io.IOException
import java.io.InterruptedIOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException
import javax.net.ssl.SSLException

enum class ErrorContext {
  FEED_SYNC,
  EPISODE_DOWNLOAD,
  AUDIO_PLAYBACK,
  TRANSCRIPT_LOAD,
  APP_UPDATE
}

class HttpStatusException(
    val statusCode: Int,
    val url: String,
    message: String = "HTTP $statusCode"
) : IOException(message)

object ErrorMessageMapper {
  private val httpCodeRegex = Regex("""HTTP\s+(\d{3})""", RegexOption.IGNORE_CASE)
  private val koreanCharRegex = Regex("[가-힣]")

  fun toUserMessage(throwable: Throwable?, context: ErrorContext): String {
    val causes = generateSequence(throwable) { it.cause }.take(8).toList()

    val statusCode =
        causes.firstNotNullOfOrNull { cause ->
          when (cause) {
            is HttpStatusException -> cause.statusCode
            else -> cause.message?.let { msg ->
              httpCodeRegex.find(msg)?.groupValues?.getOrNull(1)?.toIntOrNull()
            }
          }
        }

    if (statusCode == 404 || statusCode == 410) {
      return when (context) {
        ErrorContext.EPISODE_DOWNLOAD ->
            "서버 보관 기간이 지나 다운로드할 수 없는 에피소드입니다."
        ErrorContext.TRANSCRIPT_LOAD ->
            "서버 보관 기간이 지나 대본을 불러올 수 없습니다."
        ErrorContext.AUDIO_PLAYBACK ->
            "서버 보관 기간이 지난 에피소드입니다. 기기에 오프라인 저장된 항목만 재생할 수 있어요."
        ErrorContext.FEED_SYNC ->
            "브리핑 피드 주소를 찾을 수 없습니다. 설정의 피드 주소를 확인해 주세요."
        ErrorContext.APP_UPDATE ->
            "최신 설치 파일을 찾지 못했습니다. 잠시 후 다시 시도해 주세요."
      }
    }

    if (statusCode != null && statusCode in 500..599) {
      return "서버가 일시적으로 응답하지 않습니다. 잠시 후 다시 시도해 주세요."
    }

    val hasNetworkFailure =
        causes.any {
          it is UnknownHostException ||
              it is ConnectException ||
              it is NoRouteToHostException ||
              it is UnknownServiceException
        }
    if (hasNetworkFailure) {
      return when (context) {
        ErrorContext.EPISODE_DOWNLOAD ->
            "인터넷 연결을 확인한 뒤 다시 다운로드해 주세요."
        ErrorContext.TRANSCRIPT_LOAD ->
            "인터넷 연결이 없어 대본을 불러오지 못했습니다. 오프라인 저장 시 대본도 함께 저장됩니다."
        ErrorContext.AUDIO_PLAYBACK ->
            "인터넷 연결을 확인해 주세요. 오프라인 상태에서는 저장된 에피소드만 재생할 수 있어요."
        ErrorContext.APP_UPDATE ->
            "인터넷 연결을 확인한 뒤 업데이트를 다시 시도해 주세요."
        ErrorContext.FEED_SYNC ->
            "인터넷 연결을 확인해 주세요. 오프라인 상태에서도 저장된 브리핑은 계속 이용할 수 있어요."
      }
    }

    val hasTimeout =
        causes.any { cause ->
          cause is SocketTimeoutException || cause is InterruptedIOException
        }
    if (hasTimeout) {
      return "서버 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요."
    }

    if (causes.any { it is SSLException }) {
      return "보안 연결(HTTPS)에 실패했습니다. 네트워크 환경이나 기기 시간을 확인해 주세요."
    }

    if (statusCode != null) {
      return "서버 요청을 처리하지 못했습니다 (오류 코드 $statusCode). 잠시 후 다시 시도해 주세요."
    }

    val rawMessage = throwable?.message?.trim().orEmpty()
    if (rawMessage.isNotBlank() &&
        koreanCharRegex.containsMatchIn(rawMessage) &&
        !rawMessage.contains("HTTP ", ignoreCase = true) &&
        !rawMessage.startsWith("java.", ignoreCase = true) &&
        !rawMessage.startsWith("javax.", ignoreCase = true) &&
        !rawMessage.startsWith("okhttp", ignoreCase = true)) {
      return rawMessage
    }

    return when (context) {
      ErrorContext.FEED_SYNC ->
          "피드를 불러오지 못했습니다. 네트워크 연결을 확인한 뒤 다시 시도해 주세요."
      ErrorContext.EPISODE_DOWNLOAD ->
          "오프라인 저장에 실패했습니다. 네트워크 연결을 확인한 뒤 다시 시도해 주세요."
      ErrorContext.AUDIO_PLAYBACK ->
          "오디오를 재생하지 못했습니다. 네트워크 상태를 확인하거나 잠시 후 다시 시도해 주세요."
      ErrorContext.TRANSCRIPT_LOAD ->
          "대본을 불러오지 못했습니다. 네트워크 연결을 확인한 뒤 다시 시도해 주세요."
      ErrorContext.APP_UPDATE ->
          "설치 파일을 내려받지 못했습니다. 네트워크 연결을 확인한 뒤 다시 시도해 주세요."
    }
  }

  fun toPlaybackErrorMessage(
      httpStatusCode: Int?,
      isNetworkFailed: Boolean,
      isNetworkTimeout: Boolean,
      isFileNotFound: Boolean,
      cause: Throwable?
  ): String {
    if (httpStatusCode == 404 || httpStatusCode == 410) {
      return "서버 보관 기간이 지난 에피소드입니다. 기기에 오프라인 저장된 항목만 재생할 수 있어요."
    }
    if (httpStatusCode != null && httpStatusCode >= 500) {
      return "오디오 서버가 일시적으로 불안정합니다. 잠시 후 다시 시도해 주세요."
    }
    if (isFileNotFound) {
      return "저장된 오프라인 오디오 파일을 찾을 수 없습니다. 다시 다운로드해 주세요."
    }
    if (isNetworkTimeout) {
      return "오디오 서버 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요."
    }
    if (isNetworkFailed) {
      return "인터넷 연결을 확인해 주세요. 오프라인 상태에서는 저장된 에피소드만 재생할 수 있어요."
    }
    return toUserMessage(cause, ErrorContext.AUDIO_PLAYBACK)
  }
}
