package com.ritu.air.widget

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.ColorFilter
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.updateAll
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.ContentScale
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.ritu.air.MainActivity
import com.ritu.air.R
import com.ritu.air.data.AqiCategory
import com.ritu.air.data.FeedState
import com.ritu.air.data.ForecastRepository
import com.ritu.air.data.Source
import com.ritu.air.data.adviceLine
import com.ritu.air.data.aqiBarBitmap
import com.ritu.air.data.choosePoint
import com.ritu.air.data.formatDataUntil

// Figma "AQI · Expanded" palette
private val TEXT = Color(0xFFF2F2F2)
private val TEXT_2 = Color(0xFF9A9CA3)
private val GREY = Color(0xFF7D8088)
private val NEUTRAL_ICON = Color(0xFF9A9CA3)

private fun cp(c: Color) = ColorProvider(c)
private fun cp(argb: Long) = ColorProvider(Color(argb))

/** Everything a widget (or the notification) shows, computed once per update. */
data class WidgetModel(
    val title: String,          // area name or a status message
    val aqi: Int?,              // tomorrow (next 24 h); null -> "No data"
    val category: AqiCategory?,
    val nowAqi: Int?,
    val advice: String,
    val until: String?,         // "Data until 7:00 PM, 30 Nov" (prefixed "Sample · " for bundled data)
    val bar: Bitmap?,
    val alert: Boolean = false,
    val key: String = "",       // changes when the shown forecast changes
)

suspend fun buildWidgetModel(context: Context): WidgetModel {
    return when (val state = ForecastRepository.load(context)) {
        is FeedState.UnsupportedVersion -> WidgetModel(
            "Update the app", null, null, null, "The forecast feed has changed. Please update Ritu Air.", null, null)
        FeedState.Unavailable -> WidgetModel(
            "Air quality", null, null, null, "No forecast available yet.", null, null)
        is FeedState.Ready -> {
            val p = choosePoint(state.feed, ForecastRepository.selectedPointId(context))
                ?: return WidgetModel("Air quality", null, null, null, "No forecast available yet.", null, null)
            val untilTime = formatDataUntil(p.dataUntil)
            val sample = if (state.source == Source.SAMPLE) "Sample · " else ""
            val until = untilTime?.let { "${sample}Data until $it" } ?: sample.removeSuffix(" · ").ifEmpty { null }
            val key = "${state.feed.issued}|${p.id}"
            if (!p.hasForecast) {
                WidgetModel(p.name, null, null, p.todayAqi, "No recent station data. No forecast shown.", until,
                    aqiBarBitmap(null), key = key)
            } else {
                val cat = AqiCategory.fromLabel(p.tomorrowCategory) ?: AqiCategory.fromAqi(p.tomorrowAqi!!)
                WidgetModel(p.name, p.tomorrowAqi, cat, p.todayAqi, adviceLine(p), until,
                    aqiBarBitmap(p.tomorrowAqi), alert = p.alert != null, key = key)
            }
        }
    }
}

/** 4x2: Figma "Expanded" card. */
class AqiWidgetFull : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val m = buildWidgetModel(context)
        provideContent { FullCard(m) }
    }
}

/** 2x1: Figma "before click" pill. */
class AqiWidgetCompact : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val m = buildWidgetModel(context)
        provideContent { PillCard(m) }
    }
}

/** Redraw every widget instance of both sizes (after a refresh or a new area choice). */
suspend fun updateAllWidgets(context: Context) {
    try {
        AqiWidgetFull().updateAll(context)
        AqiWidgetCompact().updateAll(context)
    } catch (e: kotlinx.coroutines.CancellationException) {
        throw e
    } catch (e: Exception) {
        // a widget update must never crash the app or the worker
    }
}

@Composable
private fun CategoryPill(cat: AqiCategory) {
    // Tinted pill: category colour at low opacity behind category-coloured text (Figma).
    Box(
        modifier = GlanceModifier
            .background(ImageProvider(R.drawable.pill_bg), colorFilter = ColorFilter.tint(cp(cat.pillBgArgb)))
            .padding(horizontal = 14.dp, vertical = 5.dp),
    ) {
        Text(cat.label, maxLines = 1, style = TextStyle(color = cp(cat.onDarkArgb), fontSize = 13.sp, fontWeight = FontWeight.Bold))
    }
}

@Composable
private fun FullCard(m: WidgetModel) {
    val accent = m.category?.let { Color(it.onDarkArgb) } ?: NEUTRAL_ICON
    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(ImageProvider(R.drawable.widget_bg))
            .cornerRadius(22.dp)
            .clickable(actionStartActivity<MainActivity>())
            .padding(horizontal = 16.dp, vertical = 12.dp),
    ) {
        Column(modifier = GlanceModifier.fillMaxSize()) {
            // header: wind icon + "Air quality" / area name
            Row(verticalAlignment = Alignment.CenterVertically, modifier = GlanceModifier.fillMaxWidth()) {
                Image(ImageProvider(R.drawable.ic_wind), contentDescription = null,
                    modifier = GlanceModifier.size(20.dp), colorFilter = ColorFilter.tint(cp(accent)))
                Spacer(GlanceModifier.width(10.dp))
                Column {
                    Text("Air quality", style = TextStyle(color = cp(TEXT), fontSize = 13.sp, fontWeight = FontWeight.Bold))
                    val sub = if (m.nowAqi != null) "${m.title} · Now ${m.nowAqi}" else m.title
                    Text(sub, maxLines = 1, style = TextStyle(color = cp(TEXT_2), fontSize = 11.sp))
                }
            }
            Spacer(GlanceModifier.height(4.dp))
            // big number + "AQI · next 24 h" + pill on the right
            Row(verticalAlignment = Alignment.CenterVertically, modifier = GlanceModifier.fillMaxWidth()) {
                if (m.aqi != null && m.category != null) {
                    Text(m.aqi.toString(), style = TextStyle(color = cp(accent), fontSize = 40.sp, fontWeight = FontWeight.Medium))
                    Spacer(GlanceModifier.width(8.dp))
                    Text("AQI · next 24 h", style = TextStyle(color = cp(TEXT_2), fontSize = 11.sp))
                    Spacer(GlanceModifier.defaultWeight())
                    CategoryPill(m.category)
                } else {
                    Text("No data", style = TextStyle(color = cp(GREY), fontSize = 26.sp, fontWeight = FontWeight.Bold))
                }
            }
            m.bar?.let {
                Image(ImageProvider(it),
                    contentDescription = if (m.aqi != null) "CPCB AQI scale, marker at ${m.aqi}" else "CPCB AQI scale",
                    contentScale = ContentScale.FillBounds,
                    modifier = GlanceModifier.fillMaxWidth().height(12.dp))
            }
            Spacer(GlanceModifier.height(3.dp))
            // range on the left, data time on the right (never "Live")
            Row(modifier = GlanceModifier.fillMaxWidth()) {
                Text(m.category?.rangeLabel ?: "", maxLines = 1, style = TextStyle(color = cp(TEXT_2), fontSize = 10.sp))
                Spacer(GlanceModifier.defaultWeight())
                Text(m.until ?: "", maxLines = 1, style = TextStyle(color = cp(accent), fontSize = 10.sp))
            }
            Spacer(GlanceModifier.height(5.dp))
            Text(m.advice, maxLines = 2, style = TextStyle(color = cp(TEXT), fontSize = 12.sp))
        }
    }
}

@Composable
private fun PillCard(m: WidgetModel) {
    val accent = m.category?.let { Color(it.onDarkArgb) } ?: NEUTRAL_ICON
    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(ImageProvider(R.drawable.pill_card_bg))
            .cornerRadius(999.dp)
            .clickable(actionStartActivity<MainActivity>())
            .padding(horizontal = 14.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = GlanceModifier.fillMaxWidth()) {
            Image(ImageProvider(R.drawable.ic_wind), contentDescription = "Air quality, ${m.title}",
                modifier = GlanceModifier.size(20.dp), colorFilter = ColorFilter.tint(cp(accent)))
            Spacer(GlanceModifier.defaultWeight())
            Column(horizontalAlignment = Alignment.End) {
                if (m.aqi != null && m.category != null) {
                    Text(m.aqi.toString(), style = TextStyle(color = cp(accent), fontSize = 18.sp, fontWeight = FontWeight.Bold))
                    Text(m.category.label, maxLines = 1, style = TextStyle(color = cp(accent), fontSize = 10.sp))
                } else {
                    Text("No data", style = TextStyle(color = cp(GREY), fontSize = 13.sp, fontWeight = FontWeight.Bold))
                    Text(m.title, maxLines = 1, style = TextStyle(color = cp(GREY), fontSize = 9.sp))
                }
            }
        }
    }
}
