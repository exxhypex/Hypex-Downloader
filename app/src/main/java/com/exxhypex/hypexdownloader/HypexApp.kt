package com.exxhypex.hypexdownloader

import android.app.Application
import com.exxhypex.hypexdownloader.worker.RecoveryManager
import com.exxhypex.hypexdownloader.core.logging.AppLog

class HypexApp : Application() {
    override fun onCreate() {
        super.onCreate()
        AppLog.initialize(filesDir)
        AppLog.info("HypexApp", "Application started")
        RecoveryManager(this).recoverOnStartup()
    }
}
