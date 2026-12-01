# Ritu Air (Android app + home-screen widget)

Minimal Android client for the live feed
`https://ritu-air-ncr.vercel.app/api/forecast.json`
(contract: `docs/API_CONTRACT.md`, section "IMPLEMENTED: GET /api/forecast.json").
The app only renders the feed. It never computes forecasts.

- **Widget** (Jetpack Glance), two sizes:
  - **4×2:** area name, "Next 24 h" AQI in its category colour, category
    pill, 6-segment CPCB scale with a marker, "Now …", alert text or a
    tip, "Station data until …".
  - **2×1:** name, AQI, category.

  Tap opens the app. Default area: your choice, else the first area with
  an alert, else Greater Noida.
- **App** (Compose + Material 3): one screen with the 7 areas. Tap an area
  to show it on the widget. Each area has a share button, and there's a
  refresh button.
- **Data:** network first, then the last saved copy (DataStore), then the
  bundled sample (`app/src/main/assets/sample_forecast.json`, a copy of
  `web/api/forecast.json` from 2026-12-01, labelled "Sample data" when
  shown). `status: "no data"` is shown as grey "No data", never a number.
  If the feed's `version` is not 1, the app says "Update the app".
- **Refresh:** WorkManager every hour (when online), on app open, and when a widget is added.
- **Design (Figma "AQI · before / after click"):**
  - 4×2 widget = the "after click" card: tinted wind icon, "Air quality" / area · Now,
    big category-coloured number, "AQI · next 24 h", tinted pill, CPCB bar with a white
    marker, range ("201–300 · Poor") and "Data until …", tip.
  - 2×1 widget = the "before click" pill.

  It uses CPCB's 6 categories (not the Figma's 3 levels) and never says "Live".
- **Forecast notification (opt-in switch in the app):** collapsed = the pill,
  expanded = the card. It only re-posts when the forecast or area changes, so a
  dismissed card stays dismissed. It plays a sound only for a *new* Very Poor+ alert.
- **Status-bar chip (experiment, debug builds only):**
  `adb shell am start --activity-single-top -n com.ritu.air/.MainActivity --ez status_chip true|false`
  posts or removes an ongoing notification that requests Android 16 "Live Updates"
  promotion (`setRequestPromotedOngoing`, chip text "AQI 231"). Tested on a realme
  RMX3750 (Android 15, 2026-12-01): **not promoted**. The record shows only
  ONGOING_EVENT, the wind icon appears top-left, and the centre capsule stays
  system-owned (realme Fluid Cloud). It should work on Android 16+.

## Build

Needs the Android SDK (platform 37) and a JDK 17+. Android Studio's
bundled JDK works.

```bash
cd android
# local.properties (gitignored) must point at your SDK, e.g.
#   sdk.dir=D\:\\adfiles
# Windows (Git Bash):
export JAVA_HOME="/d/Android Studio/jbr"
./gradlew assembleDebug
```

The APK is written to `android/app/build/outputs/apk/debug/app-debug.apk`.

Versions: AGP 9.5.3 (built-in Kotlin), Kotlin 2.4.21, Gradle 9.6.0
(wrapper pinned by SHA-256), Compose BOM 2026.09.00 (Compose 1.12.1),
Glance 1.2.0, WorkManager 2.12.0, DataStore 1.3.0, OkHttp 5.5.1,
kotlinx.serialization 1.13.0. minSdk 26, target/compileSdk 37.

To use the newest Compose BOM (2026.11.01, Compose 1.13), first install
**Android SDK Platform 37.1** (Android Studio → SDK Manager → SDK
Platforms). Then set `compileSdk` to 37.1 and update the BOM in
`app/build.gradle.kts`.

## Install on a phone

1. On the phone: Settings → About phone → tap "Build number" 7 times,
   then Settings → Developer options → USB debugging: on.
2. Connect by USB and accept the "Allow USB debugging" prompt.
3. Check `adb devices` (adb is in `<sdk>/platform-tools`) lists the phone,
   then run:
   ```bash
   adb install -r app/build/outputs/apk/debug/app-debug.apk
   ```

Or copy the APK to the phone and open it (allow "install unknown apps"
for your file manager).

## Add the widget

Long-press an empty spot on the home screen → **Widgets** → **Ritu
Air** → drag **Ritu Air (4×2)** or **Ritu Air (2×1)** onto the screen.
To change the area, open the app and tap it.

## Notes

- Experimental forecast. Show the feed's `truth_note`, which the app does in
  its footer. No probability percentages are shown anywhere.
- "Next 24 h" starts at the station's `data_until`, which can be hours
  ago because CPCB data reaches OpenAQ in batches. That's why the widget
  never says "Tomorrow" or "Live".
