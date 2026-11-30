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

private val CARD = Color(0xFF1B1D21)
private val TEXT = Color(0xFFF2F2F2)
private val TEXT_2 = Color(0xFFA8ABB2)
private val GREY = Color(0xFF8A8D93)

private fun cp(c: Color) = ColorProvider(c)
private fun cp(argb: Long) = ColorProvider(Color(argb))

/** Everything a widget layout needs, computed once per update. */
data class WidgetModel(
    val title: String,                 // point name or a status message
    val aqi: Int?,                     // null -> "No data"
    val category: AqiCategory?,
    val nowLine: String?,
    val advice: String,
    val footer: String,
    val bar: Bitmap?,
)

suspend fun buildWidgetModel(context: Context): WidgetModel {
    return when (val state = ForecastRepository.load(context)) {
        is FeedState.UnsupportedVersion -> WidgetModel(
            "Update the app", null, null, null,
            "The forecast feed has changed. Please update Ritu Air.", "", null)
        FeedState.Unavailable -> WidgetModel(
            "Air quality", null, null, null, "No forecast available yet.", "", null)
        is FeedState.Ready -> {
            val p = choosePoint(state.feed, ForecastRepository.selectedPointId(context))
            if (p == null) {
                WidgetModel("Air quality", null, null, null, "No forecast available yet.", "", null)
            } else {
                val until = formatDataUntil(p.dataUntil)
                val sample = if (state.source == Source.SAMPLE) "Sample data · " else ""
                val footer = if (until != null) "${sample}Station data until $until" else sample.trimEnd(' ', '·')
                if (!p.hasForecast) {
                    WidgetModel(p.name, null, null, null,
                        "No recent station data. No forecast shown.", footer, aqiBarBitmap(null))
                } else {
                    val cat = AqiCategory.fromLabel(p.tomorrowCategory) ?: AqiCategory.fromAqi(p.tomorrowAqi!!)
                    val now = if (p.todayAqi != null) "Now ${p.todayAqi} · ${p.todayCategory ?: ""}".trimEnd(' ', '·') else "Now: no data"
                    WidgetModel(p.name, p.tomorrowAqi, cat, now, adviceLine(p), footer, aqiBarBitmap(p.tomorrowAqi))
                }
            }
        }
    }
}

/** 4x2: full card. */
class AqiWidgetFull : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val m = buildWidgetModel(context)
        provideContent { FullCard(m) }
    }
}

/** 2x1: compact (name, AQI, category). */
class AqiWidgetCompact : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val m = buildWidgetModel(context)
        provideContent { CompactCard(m) }
    }
}

/** Redraw every widget instance of both sizes (after a refresh or a new point choice). */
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
private fun CardFrame(content: @Composable () -> Unit) {
    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(ImageProvider(R.drawable.widget_bg))
            .cornerRadius(20.dp)
            .clickable(actionStartActivity<MainActivity>())
            .padding(horizontal = 14.dp, vertical = 10.dp),
    ) { content() }
}

@Composable
private fun Pill(cat: AqiCategory?) {
    if (cat == null) return
    Box(
        modifier = GlanceModifier
            .background(ImageProvider(R.drawable.pill_bg), colorFilter = ColorFilter.tint(cp(cat.argb)))
            .padding(horizontal = 8.dp, vertical = 2.dp),
    ) {
        Text(cat.label, style = TextStyle(color = cp(cat.onArgb), fontSize = 12.sp, fontWeight = FontWeight.Bold))
    }
}

@Composable
private fun FullCard(m: WidgetModel) = CardFrame {
    Column(modifier = GlanceModifier.fillMaxSize()) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = GlanceModifier.fillMaxWidth()) {
            Image(ImageProvider(R.drawable.ic_wind), contentDescription = null,
                modifier = GlanceModifier.size(16.dp), colorFilter = ColorFilter.tint(cp(TEXT_2)))
            Spacer(GlanceModifier.width(6.dp))
            Text("Air quality", style = TextStyle(color = cp(TEXT_2), fontSize = 12.sp))
            Spacer(GlanceModifier.width(6.dp))
            Text(m.title, maxLines = 1, style = TextStyle(color = cp(TEXT), fontSize = 13.sp, fontWeight = FontWeight.Bold))
        }
        Spacer(GlanceModifier.height(2.dp))
        Row(verticalAlignment = Alignment.CenterVertically, modifier = GlanceModifier.fillMaxWidth()) {
            Column {
                Text("Next 24 h", style = TextStyle(color = cp(TEXT_2), fontSize = 11.sp))
                if (m.aqi != null && m.category != null) {
                    Text(m.aqi.toString(), style = TextStyle(color = cp(m.category.argb), fontSize = 34.sp, fontWeight = FontWeight.Bold))
                } else {
                    Text("No data", style = TextStyle(color = cp(GREY), fontSize = 24.sp, fontWeight = FontWeight.Bold))
                }
            }
            Spacer(GlanceModifier.width(10.dp))
            Column {
                Pill(m.category)
                if (m.nowLine != null) {
                    Spacer(GlanceModifier.height(4.dp))
                    Text(m.nowLine, maxLines = 1, style = TextStyle(color = cp(TEXT_2), fontSize = 12.sp))
                }
            }
        }
        m.bar?.let {
            Image(ImageProvider(it),
                contentDescription = if (m.aqi != null) "CPCB AQI scale, marker at ${m.aqi}" else "CPCB AQI scale",
                contentScale = ContentScale.FillBounds,
                modifier = GlanceModifier.fillMaxWidth().height(14.dp))
        }
        Spacer(GlanceModifier.height(4.dp))
        Text(m.advice, maxLines = 2, style = TextStyle(color = cp(TEXT), fontSize = 12.sp))
        Spacer(GlanceModifier.defaultWeight())
        if (m.footer.isNotEmpty()) {
            Text(m.footer, maxLines = 1, style = TextStyle(color = cp(GREY), fontSize = 10.sp))
        }
    }
}

@Composable
private fun CompactCard(m: WidgetModel) = CardFrame {
    Column(modifier = GlanceModifier.fillMaxSize(), verticalAlignment = Alignment.CenterVertically) {
        Text(m.title, maxLines = 1, style = TextStyle(color = cp(TEXT_2), fontSize = 11.sp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (m.aqi != null && m.category != null) {
                Text(m.aqi.toString(), style = TextStyle(color = cp(m.category.argb), fontSize = 24.sp, fontWeight = FontWeight.Bold))
                Spacer(GlanceModifier.width(6.dp))
                Pill(m.category)
            } else {
                Text("No data", style = TextStyle(color = cp(GREY), fontSize = 16.sp, fontWeight = FontWeight.Bold))
            }
        }
    }
}
