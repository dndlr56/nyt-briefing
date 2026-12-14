package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.worker.BriefingScheduleCalculator
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.ZonedDateTime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class BriefingScheduleCalculatorTest {
  private val kst = BriefingScheduleCalculator.KST_ZONE

  private fun kstTime(
      year: Int = 2026,
      month: Int = 12,
      day: Int = 15,
      hour: Int,
      minute: Int
  ): ZonedDateTime = ZonedDateTime.of(year, month, day, hour, minute, 0, 0, kst)

  @Test
  fun parseDateSlug_handlesCompactDashedAndInvalidSlugs() {
    assertEquals(LocalDate.of(2026, 12, 15), BriefingScheduleCalculator.parseDateSlug("20261215"))
    assertEquals(LocalDate.of(2026, 12, 15), BriefingScheduleCalculator.parseDateSlug("2026-12-15"))
    assertNull(BriefingScheduleCalculator.parseDateSlug(""))
    assertNull(BriefingScheduleCalculator.parseDateSlug(null))
    assertNull(BriefingScheduleCalculator.parseDateSlug("invalid"))
    assertNull(BriefingScheduleCalculator.parseDateSlug("20261345"))
  }

  @Test
  fun beforeMorningWindow_schedulesAtMorningWindowStart() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 5, minute = 0)
        )
    assertEquals(kstTime(hour = 6, minute = 40), next)
  }

  @Test
  fun insideMorningWindow_pollsEvery15MinutesWhenUndelivered() {
    val now = kstTime(hour = 7, minute = 10)
    assertEquals(
        kstTime(hour = 7, minute = 25),
        BriefingScheduleCalculator.computeNextCheckTime(now)
    )
  }

  @Test
  fun insideMorningWindow_jumpsToDeepDiveWhenTodayMorningArrived() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 7, minute = 40),
            lastMorningDateSlug = "20261215"
        )
    assertEquals(kstTime(hour = 18, minute = 30), next)
  }

  @Test
  fun nearMorningWindowEnd_respectsInclusiveBoundary() {
    assertEquals(
        kstTime(hour = 18, minute = 30),
        BriefingScheduleCalculator.computeNextCheckTime(kstTime(hour = 8, minute = 50))
    )
    assertEquals(
        kstTime(hour = 9, minute = 0),
        BriefingScheduleCalculator.computeNextCheckTime(kstTime(hour = 8, minute = 45))
    )
  }

  @Test
  fun middayBetweenWindows_schedulesAtDeepDiveWindowStart() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 12, minute = 0),
            lastMorningDateSlug = "20261215"
        )
    assertEquals(kstTime(hour = 18, minute = 30), next)
  }

  @Test
  fun insideDeepDiveWindow_pollsEvery15MinutesWhenUndelivered() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 19, minute = 30),
            lastMorningDateSlug = "20261215",
            lastDeepDateSlug = "2026-12-14"
        )
    assertEquals(kstTime(hour = 19, minute = 45), next)
  }

  @Test
  fun insideDeepDiveWindow_jumpsToTomorrowMorningWhenTodayDeepDiveArrived() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 19, minute = 55),
            lastMorningDateSlug = "20261215",
            lastDeepDateSlug = "2026-12-15"
        )
    assertEquals(kstTime(day = 16, hour = 6, minute = 40), next)
  }

  @Test
  fun afterDeepDiveWindow_schedulesTomorrowMorning() {
    val next =
        BriefingScheduleCalculator.computeNextCheckTime(
            nowKst = kstTime(hour = 22, minute = 0),
            lastMorningDateSlug = "20261215"
        )
    assertEquals(kstTime(day = 16, hour = 6, minute = 40), next)
  }

  @Test
  fun utcInput_convertsToKstAndComputesExactDelayMillis() {
    val utcNow = ZonedDateTime.of(2026, 12, 14, 22, 0, 0, 0, ZoneOffset.UTC) // 07:00 KST on Dec 15
    val next = BriefingScheduleCalculator.computeNextCheckTime(utcNow)
    assertEquals(kstTime(hour = 7, minute = 15), next)

    val delayMillis = BriefingScheduleCalculator.computeNextDelayMillis(utcNow)
    assertEquals(15L * 60L * 1000L, delayMillis)
  }
}
