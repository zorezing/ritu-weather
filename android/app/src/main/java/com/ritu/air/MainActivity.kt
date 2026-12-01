package com.ritu.air

import android.Manifest
import android.content.Intent
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.lifecycle.lifecycleScope
import androidx.compose.material3.Switch
import com.ritu.air.notify.AqiNotifier
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ritu.air.data.AqiCategory
import com.ritu.air.data.FeedState
import com.ritu.air.data.ForecastRepository
import com.ritu.air.data.Point
import com.ritu.air.data.Source
import com.ritu.air.data.choosePoint
import com.ritu.air.data.formatDataUntil
import com.ritu.air.widget.updateAllWidgets
import com.ritu.air.work.Refresh
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        Refresh.schedule(this)
        handleDebugIntent(intent)
        setContent { RituTheme { MainScreen() } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleDebugIntent(intent)
    }

    /** Debug builds only: `adb shell am start -n com.ritu.air/.MainActivity --ez status_chip true|false`. */
    private fun handleDebugIntent(intent: Intent?) {
        if (!BuildConfig.DEBUG || intent?.hasExtra("status_chip") != true) return
        val on = intent.getBooleanExtra("status_chip", false)
        lifecycleScope.launch {
            if (on) AqiNotifier.postStatusChip(this@MainActivity) else AqiNotifier.cancelStatusChip(this@MainActivity)
        }
    }
}

@Composable
private fun RituTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val ctx = LocalContext.current
    val scheme = when {
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> if (dark) dynamicDarkColorScheme(ctx) else dynamicLightColorScheme(ctx)
        dark -> darkColorScheme()
        else -> lightColorScheme()
    }
    MaterialTheme(colorScheme = scheme, content = content)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun MainScreen() {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    var state by remember { mutableStateOf<FeedState?>(null) }
    var selected by remember { mutableStateOf<String?>(null) }
    var refreshing by remember { mutableStateOf(false) }

    var notifOn by remember { mutableStateOf(false) }

    suspend fun refresh(showResult: Boolean) {
        refreshing = true
        val fresh = ForecastRepository.refresh(ctx)
        state = ForecastRepository.load(ctx, freshFromNetwork = fresh)
        refreshing = false
        updateAllWidgets(ctx)
        AqiNotifier.update(ctx)
        if (showResult && !fresh) snackbar.showSnackbar("Offline. Showing the last saved forecast.")
    }

    suspend fun setNotif(on: Boolean) {
        ForecastRepository.setNotificationsEnabled(ctx, on)
        notifOn = on
        if (on) AqiNotifier.update(ctx, force = true) else AqiNotifier.cancel(ctx)
    }

    val askPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        scope.launch {
            if (granted) setNotif(true)
            else snackbar.showSnackbar("Notifications are blocked. Allow them in Settings to see the forecast card.")
        }
    }

    LaunchedEffect(Unit) {
        state = ForecastRepository.load(ctx)          // instant: cache or bundled sample
        selected = ForecastRepository.selectedPointId(ctx)
        notifOn = ForecastRepository.notificationsEnabled(ctx) && AqiNotifier.canPost(ctx)
        refresh(showResult = true)                    // then the network
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Ritu Air") },
                actions = {
                    if (refreshing) {
                        CircularProgressIndicator(Modifier.padding(12.dp).size(22.dp), strokeWidth = 2.dp)
                    } else {
                        IconButton(onClick = { scope.launch { refresh(showResult = true) } }) {
                            Icon(Icons.Filled.Refresh, contentDescription = "Refresh")
                        }
                    }
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { pad ->
        when (val s = state) {
            null -> Box(Modifier.fillMaxSize().padding(pad), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            is FeedState.UnsupportedVersion -> Message(pad, "Update the app",
                "The forecast feed has changed (version ${s.version ?: "?"}). Please install the latest Ritu Air.")
            FeedState.Unavailable -> Message(pad, "No forecast available", "Check your connection and tap refresh.")
            is FeedState.Ready -> {
                val widgetPoint = choosePoint(s.feed, selected)?.id
                LazyColumn(contentPadding = PaddingValues(bottom = 24.dp), modifier = Modifier.padding(pad)) {
                    item { SourceLine(s) }
                    item {
                        NotificationToggle(on = notifOn) { want ->
                            scope.launch {
                                if (!want) setNotif(false)
                                else if (AqiNotifier.canPost(ctx)) setNotif(true)
                                else if (Build.VERSION.SDK_INT >= 33) askPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                            }
                        }
                        HorizontalDivider()
                    }
                    items(s.feed.points, key = { it.id }) { p ->
                        PointRow(
                            p = p,
                            isWidget = p.id == widgetPoint,
                            onSelect = {
                                scope.launch {
                                    ForecastRepository.setSelectedPoint(ctx, p.id)
                                    selected = p.id
                                    updateAllWidgets(ctx)
                                    AqiNotifier.update(ctx, force = true)
                                    snackbar.showSnackbar("Widget now shows ${p.name}")
                                }
                            },
                            onShare = { share(ctx, p) },
                        )
                        HorizontalDivider()
                    }
                    item { Footer(s.feed.truthNote) }
                }
            }
        }
    }
}

@Composable
private fun NotificationToggle(on: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().clickable { onChange(!on) }.padding(horizontal = 16.dp, vertical = 8.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text("Forecast in notifications", fontWeight = FontWeight.SemiBold)
            Text("Card for your widget area. Sound only for new Very Poor+ alerts.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Switch(checked = on, onCheckedChange = onChange)
    }
}

@Composable
private fun SourceLine(s: FeedState.Ready) {
    val text = when (s.source) {
        Source.NETWORK -> "Latest forecast"
        Source.CACHE -> "Saved forecast (offline)"
        Source.SAMPLE -> "Sample data bundled with the app (no connection yet)"
    }
    Text(
        "$text · tap an area to show it on the widget",
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
    )
}

@Composable
private fun PointRow(p: Point, isWidget: Boolean, onSelect: () -> Unit, onShare: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().clickable(onClick = onSelect).padding(start = 16.dp, end = 4.dp, top = 10.dp, bottom = 10.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(p.name, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                if (isWidget) {
                    Spacer(Modifier.width(6.dp))
                    Text("WIDGET", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                }
            }
            val now = if (p.todayAqi != null) "Now ${p.todayAqi} · ${p.todayCategory ?: ""}" else "Now: no data"
            Text(now, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            formatDataUntil(p.dataUntil)?.let {
                Text("Station data until $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        Column(horizontalAlignment = Alignment.End) {
            Text("Next 24 h", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (p.hasForecast) {
                val cat = AqiCategory.fromLabel(p.tomorrowCategory) ?: AqiCategory.fromAqi(p.tomorrowAqi!!)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(p.tomorrowAqi.toString(), fontSize = 22.sp, fontWeight = FontWeight.Bold)
                    Text(
                        cat.label, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(cat.onArgb),
                        modifier = Modifier.background(Color(cat.argb), RoundedCornerShape(50)).padding(horizontal = 8.dp, vertical = 2.dp),
                    )
                }
            } else {
                Text("No data", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = Color(0xFF8A8D93))
            }
        }
        IconButton(onClick = onShare) { Icon(Icons.Filled.Share, contentDescription = "Share ${p.name}") }
    }
}

@Composable
private fun Footer(truthNote: String?) {
    Column(Modifier.padding(16.dp)) {
        if (!truthNote.isNullOrBlank()) {
            Text(truthNote, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.size(8.dp))
        }
        Text("Data: CPCB via OpenAQ · Weather: ECMWF via Open-Meteo",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun Message(pad: PaddingValues, title: String, body: String) {
    Column(Modifier.fillMaxSize().padding(pad).padding(24.dp), verticalArrangement = Arrangement.Center) {
        Text(title, style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.size(8.dp))
        Text(body, style = MaterialTheme.typography.bodyMedium)
    }
}

private fun share(ctx: android.content.Context, p: Point) {
    val text = when {
        p.alert != null -> p.alert
        p.hasForecast -> "${p.name}: next 24 h air quality ${p.tomorrowCategory} (AQI ${p.tomorrowAqi})."
        else -> "${p.name}: no recent station data right now."
    } + "\n" + BuildConfig.SITE_URL
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, text)
    }
    try {
        ctx.startActivity(Intent.createChooser(send, "Share air quality").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (e: Exception) { /* no share target: ignore */ }
}
