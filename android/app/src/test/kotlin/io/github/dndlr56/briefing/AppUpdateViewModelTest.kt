package io.github.dndlr56.briefing

import io.github.dndlr56.briefing.data.local.AppSettings
import io.github.dndlr56.briefing.data.update.AppUpdateRelease
import io.github.dndlr56.briefing.ui.AppUpdateViewModel
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AppUpdateViewModelTest {
  private val testDispatcher = UnconfinedTestDispatcher()

  @Before
  fun setUp() {
    Dispatchers.setMain(testDispatcher)
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  private fun sampleRelease(tag: String = "v1.1.4") =
      AppUpdateRelease(
          tagName = tag,
          versionName = tag.removePrefix("v"),
          title = "Briefing $tag",
          highlights = listOf("개선 사항"),
          rawNotes = "- 개선 사항",
          apkUrl = "https://example.com/Briefing-$tag.apk",
          apkFileName = "Briefing-$tag.apk",
          apkSizeBytes = 10_000_000L,
          checksumUrl = "",
          htmlUrl = "https://github.com/dndlr56/nyt-briefing/releases/tag/$tag"
      )

  @Test
  fun autoCheck_suppressesDialogWhenTagAlreadyDismissed_andManualCheckShowsDialog() = runTest {
    val gateway = FakeAppUpdateGateway("1.1.3").apply {
      checkResult = { sampleRelease("v1.1.4") }
    }
    val settings = FakeSettingsStore(AppSettings(dismissedUpdateTag = "v1.1.4"))
    val vm = AppUpdateViewModel(gateway, settings, autoCheckOnInit = true)

    assertEquals("v1.1.4", vm.uiState.value.availableUpdate?.tagName)
    assertFalse(vm.uiState.value.showUpdateDialog)

    vm.checkForUpdates(manual = true)
    assertTrue(vm.uiState.value.showUpdateDialog)
  }

  @Test
  fun manualCheck_emitsUpToDateBannerWhenNoRelease() = runTest {
    val gateway = FakeAppUpdateGateway("1.1.4").apply {
      checkResult = { null }
    }
    val vm = AppUpdateViewModel(gateway, FakeSettingsStore(), autoCheckOnInit = false)

    var banner: String? = null
    vm.checkForUpdates(manual = true) { banner = it }

    assertNull(vm.uiState.value.availableUpdate)
    assertFalse(vm.uiState.value.showUpdateDialog)
    assertTrue(banner?.contains("1.1.4") == true)
  }

  @Test
  fun manualCheck_emitsErrorBannerOnFailure() = runTest {
    val gateway = FakeAppUpdateGateway("1.1.4").apply {
      checkResult = { throw IOException("network error") }
    }
    val vm = AppUpdateViewModel(gateway, FakeSettingsStore(), autoCheckOnInit = false)

    var banner: String? = null
    vm.checkForUpdates(manual = true) { banner = it }

    assertFalse(vm.uiState.value.isCheckingUpdate)
    assertNotNull(banner)
    assertTrue(banner?.startsWith("업데이트 확인 실패:") == true)
  }
}
