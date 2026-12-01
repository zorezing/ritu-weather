package com.ritu.air.notify

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.view.View
import android.widget.RemoteViews
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.ritu.air.MainActivity
import com.ritu.air.R
import com.ritu.air.data.ForecastRepository
import com.ritu.air.widget.buildWidgetModel
import kotlinx.coroutines.CancellationException

/**
 * Optional forecast notification in the Figma style: collapsed = "before click" pill,
 * expanded = "after click" card. Opt-in from the app. Re-posted only when the shown
 * forecast or area changes (so a dismissed notification stays dismissed), and it makes
 * a sound only for a NEW alert. No probabilities, never "Live".
 */
object AqiNotifier {
    private const val ID = 1001
    private const val CH_FORECAST = "aqi_forecast"
    private const val CH_ALERT = "aqi_alert"
    private const val NEUTRAL = 0xFF9A9CA3.toInt()

    fun canPost(context: Context): Boolean =
        Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    private fun ensureChannels(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        nm.createNotificationChannel(NotificationChannel(CH_FORECAST, "Air quality forecast", NotificationManager.IMPORTANCE_LOW).apply {
            description = "Next 24 h AQI for your chosen area (silent)"
            setShowBadge(false)
        })
        nm.createNotificationChannel(NotificationChannel(CH_ALERT, "Air quality alerts", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "When the next 24 h forecast is Very Poor or worse"
        })
    }

    /** Post or update the notification if it's enabled. [force] re-posts even if nothing changed. */
    suspend fun update(context: Context, force: Boolean = false) {
        try {
            if (!ForecastRepository.notificationsEnabled(context) || !canPost(context)) return
            val m = buildWidgetModel(context)
            if (!force && m.key.isNotEmpty() && m.key == ForecastRepository.lastNotifiedKey(context)) return
            ensureChannels(context)

            val accent = m.category?.onDarkArgb?.toInt() ?: NEUTRAL
            val big = RemoteViews(context.packageName, R.layout.notif_expanded).apply {
                setInt(R.id.n_icon, "setColorFilter", accent)
                setTextViewText(R.id.n_sub, if (m.nowAqi != null) "${m.title} · Now ${m.nowAqi}" else m.title)
                if (m.aqi != null && m.category != null) {
                    setTextViewText(R.id.n_aqi, m.aqi.toString())
                    setTextColor(R.id.n_aqi, accent)
                    setViewVisibility(R.id.n_aqi_label, View.VISIBLE)
                    setViewVisibility(R.id.n_pill_box, View.VISIBLE)
                    setTextViewText(R.id.n_pill, m.category.label)
                    setTextColor(R.id.n_pill, accent)
                    setInt(R.id.n_pill_bg, "setColorFilter", m.category.pillBgArgb.toInt())
                    setTextViewText(R.id.n_range, m.category.rangeLabel)
                } else {
                    setTextViewText(R.id.n_aqi, "No data")
                    setTextColor(R.id.n_aqi, NEUTRAL)
                    setViewVisibility(R.id.n_aqi_label, View.GONE)
                    setViewVisibility(R.id.n_pill_box, View.GONE)
                    setTextViewText(R.id.n_range, "")
                }
                m.bar?.let { setImageViewBitmap(R.id.n_bar, it) }
                setTextViewText(R.id.n_until, m.until ?: "")
                setTextColor(R.id.n_until, accent)
                setTextViewText(R.id.n_advice, m.advice)
            }
            val small = RemoteViews(context.packageName, R.layout.notif_collapsed).apply {
                setInt(R.id.c_icon, "setColorFilter", accent)
                setTextViewText(R.id.c_name, "${m.title} · next 24 h")
                if (m.aqi != null && m.category != null) {
                    setTextViewText(R.id.c_aqi, m.aqi.toString())
                    setTextViewText(R.id.c_cat, m.category.label)
                } else {
                    setTextViewText(R.id.c_aqi, "No data")
                    setTextViewText(R.id.c_cat, "")
                }
                setTextColor(R.id.c_aqi, accent)
                setTextColor(R.id.c_cat, accent)
            }

            val newAlert = m.alert && m.key != ForecastRepository.lastAlertKey(context)
            val open = PendingIntent.getActivity(
                context, 0, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val summary = if (m.aqi != null && m.category != null) "${m.title}: next 24 h AQI ${m.aqi} · ${m.category.label}"
                          else "${m.title}: no data"
            val n = NotificationCompat.Builder(context, if (newAlert) CH_ALERT else CH_FORECAST)
                .setSmallIcon(R.drawable.ic_wind)
                .setColor(accent)
                .setContentTitle("Air quality")
                .setContentText(summary)            // used by accessibility / where custom views aren't shown
                .setStyle(NotificationCompat.DecoratedCustomViewStyle())
                .setCustomContentView(small)
                .setCustomBigContentView(big)
                .setContentIntent(open)
                .setOnlyAlertOnce(!newAlert)
                .setSilent(!newAlert)
                .setShowWhen(false)
                .setCategory(NotificationCompat.CATEGORY_STATUS)
                .build()
            NotificationManagerCompat.from(context).notify(ID, n)
            ForecastRepository.setLastNotifiedKey(context, m.key)
            if (newAlert) ForecastRepository.setLastAlertKey(context, m.key)
        } catch (e: CancellationException) {
            throw e
        } catch (e: SecurityException) {
            // permission revoked between check and post
        } catch (e: Exception) {
            // never crash for a notification
        }
    }

    // --- Experiment: status-bar chip via Android 16 "Live Updates" (promoted ongoing notification) ---
    private const val CHIP_ID = 1002
    private const val CH_CHIP = "aqi_status_chip"

    /**
     * Posts an ongoing, standard-template notification that REQUESTS promotion to a status-bar chip,
     * with short chip text like "AQI 231". Android 16+ may show it as a chip; Android 15 ignores the
     * request. OEM UIs (e.g. realme Fluid Cloud) decide on their own whether to show it.
     */
    suspend fun postStatusChip(context: Context) {
        try {
            if (!canPost(context)) return
            val m = buildWidgetModel(context)
            val nm = context.getSystemService(NotificationManager::class.java) ?: return
            nm.createNotificationChannel(NotificationChannel(CH_CHIP, "Status bar AQI (experimental)", NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = "Ongoing next 24 h AQI; may appear as a status bar chip on supported phones"
                setSound(null, null)
                enableVibration(false)
            })
            val chip = if (m.aqi != null) "AQI ${m.aqi}" else "AQI –"
            val text = if (m.aqi != null && m.category != null)
                "Next 24 h ${m.aqi} · ${m.category.label}${m.until?.let { " · $it" } ?: ""}" else "No data"
            val open = PendingIntent.getActivity(context, 1, Intent(context, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val n = NotificationCompat.Builder(context, CH_CHIP)
                .setSmallIcon(R.drawable.ic_wind)
                .setContentTitle("Air quality · ${m.title}")
                .setContentText(text)
                .setStyle(NotificationCompat.BigTextStyle().bigText("$text\n${m.advice}"))
                .setOngoing(true)
                .setRequestPromotedOngoing(true)
                .setShortCriticalText(chip)
                .setCategory(NotificationCompat.CATEGORY_STATUS)
                .setSilent(true)
                .setContentIntent(open)
                .build()
            NotificationManagerCompat.from(context).notify(CHIP_ID, n)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) { }
    }

    fun cancelStatusChip(context: Context) {
        try { NotificationManagerCompat.from(context).cancel(CHIP_ID) } catch (e: Exception) { }
    }

    fun cancel(context: Context) {
        try { NotificationManagerCompat.from(context).cancel(ID) } catch (e: Exception) { }
    }
}
