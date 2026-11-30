package com.ritu.air

import android.app.Application
import com.ritu.air.work.Refresh

class RituApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Refresh.schedule(this)
    }
}
