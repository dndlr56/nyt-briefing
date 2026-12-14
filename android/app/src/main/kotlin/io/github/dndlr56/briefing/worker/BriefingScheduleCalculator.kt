package io.github.dndlr56.briefing.worker

import java.time.Duration
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

object BriefingScheduleCalculator {
  val KST_ZONE: ZoneId = ZoneId.of("Asia/Seoul")
  val MORNING_WINDOW_START: LocalTime = LocalTime.of(6, 40)
  val MORNING_WINDOW_END: LocalTime = LocalTime.of(9, 0)
  val DEEP_DIVE_WINDOW_START: LocalTime = LocalTime.of(18, 30)
  val DEEP_DIVE_WINDOW_END: LocalTime = LocalTime.of(21, 30)
  const val CHECK_INTERVAL_MINUTES: Long = 15L

  fun parseDateSlug(rawSlug: String?): LocalDate? {
    val digits = rawSlug.orEmpty().filter { it.isDigit() }
    if (digits.length != 8) return null
    return runCatching {
      LocalDate.of(
          digits.substring(0, 4).toInt(),
          digits.substring(4, 6).toInt(),
          digits.substring(6, 8).toInt()
      )
    }.getOrNull()
  }

  fun isDeliveredOnDate(dateSlug: String?, targetDateKst: LocalDate): Boolean {
    return parseDateSlug(dateSlug) == targetDateKst
  }

  fun computeNextCheckTime(
      nowKst: ZonedDateTime,
      intervalMinutes: Long = CHECK_INTERVAL_MINUTES,
      lastMorningDateSlug: String = "",
      lastDeepDateSlug: String = ""
  ): ZonedDateTime {
    val now = nowKst.withZoneSameInstant(KST_ZONE)
    val stepMinutes = intervalMinutes.coerceAtLeast(1L)
    val today = now.toLocalDate()
    val morningDone = isDeliveredOnDate(lastMorningDateSlug, today)
    val deepDone = isDeliveredOnDate(lastDeepDateSlug, today)

    val morningStart = today.atTime(MORNING_WINDOW_START).atZone(KST_ZONE)
    val morningEnd = today.atTime(MORNING_WINDOW_END).atZone(KST_ZONE)
    val deepStart = today.atTime(DEEP_DIVE_WINDOW_START).atZone(KST_ZONE)
    val deepEnd = today.atTime(DEEP_DIVE_WINDOW_END).atZone(KST_ZONE)
    val tomorrowMorningStart = today.plusDays(1).atTime(MORNING_WINDOW_START).atZone(KST_ZONE)

    return when {
      now.isBefore(morningStart) -> {
        when {
          !morningDone -> morningStart
          !deepDone -> deepStart
          else -> tomorrowMorningStart
        }
      }
      !now.isAfter(morningEnd) -> {
        if (!morningDone) {
          val candidate = now.plusMinutes(stepMinutes)
          if (!candidate.isAfter(morningEnd)) {
            return candidate
          }
        }
        if (!deepDone) deepStart else tomorrowMorningStart
      }
      now.isBefore(deepStart) -> {
        if (!deepDone) deepStart else tomorrowMorningStart
      }
      !now.isAfter(deepEnd) -> {
        if (!deepDone) {
          val candidate = now.plusMinutes(stepMinutes)
          if (!candidate.isAfter(deepEnd)) {
            return candidate
          }
        }
        tomorrowMorningStart
      }
      else -> tomorrowMorningStart
    }
  }

  fun computeNextDelayMillis(
      nowKst: ZonedDateTime,
      intervalMinutes: Long = CHECK_INTERVAL_MINUTES,
      lastMorningDateSlug: String = "",
      lastDeepDateSlug: String = ""
  ): Long {
    val normalizedNow = nowKst.withZoneSameInstant(KST_ZONE)
    val next =
        computeNextCheckTime(
            nowKst = normalizedNow,
            intervalMinutes = intervalMinutes,
            lastMorningDateSlug = lastMorningDateSlug,
            lastDeepDateSlug = lastDeepDateSlug
        )
    return Duration.between(normalizedNow, next).toMillis().coerceAtLeast(1_000L)
  }
}
