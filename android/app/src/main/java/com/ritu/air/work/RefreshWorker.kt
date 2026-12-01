package com.ritu.air.work

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.ritu.air.data.ForecastRepository
import com.ritu.air.notify.AqiNotifier
import com.ritu.air.widget.updateAllWidgets
import java.util.concurrent.TimeUnit

/** Fetch the feed (keeps the cache when offline) and redraw the widgets. */
class RefreshWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        ForecastRepository.refresh(applicationContext)
        updateAllWidgets(applicationContext)
        AqiNotifier.update(applicationContext)
        return Result.success()
    }
}

object Refresh {
    private const val PERIODIC = "ritu-air-refresh-hourly"
    private const val NOW = "ritu-air-refresh-now"
    private val online = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    /** Every hour while online. KEEP so repeated calls don't reset the schedule. */
    fun schedule(context: Context) {
        try {
            val req = PeriodicWorkRequestBuilder<RefreshWorker>(1, TimeUnit.HOURS).setConstraints(online).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(PERIODIC, ExistingPeriodicWorkPolicy.KEEP, req)
        } catch (e: Exception) { /* never crash */ }
    }

    /** One-off refresh as soon as the device is online. */
    fun now(context: Context) {
        try {
            val req = OneTimeWorkRequestBuilder<RefreshWorker>().setConstraints(online).build()
            WorkManager.getInstance(context).enqueueUniqueWork(NOW, ExistingWorkPolicy.REPLACE, req)
        } catch (e: Exception) { /* never crash */ }
    }
}
