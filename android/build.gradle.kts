// Versions: latest stable on Google Maven / Maven Central as of 2026-12-01.
// AGP 9 has built-in Kotlin support, so the kotlin-android plugin is not applied.
plugins {
    id("com.android.application") version "9.5.3" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.4.21" apply false
    id("org.jetbrains.kotlin.plugin.serialization") version "2.4.21" apply false
}
