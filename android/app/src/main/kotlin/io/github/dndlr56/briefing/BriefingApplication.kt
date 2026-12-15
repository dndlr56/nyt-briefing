package io.github.dndlr56.briefing

import android.app.Application

class BriefingApplication : Application() {
  val container: AppContainer by lazy { AppContainer(this) }
}
