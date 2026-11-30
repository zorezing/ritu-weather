package com.ritu.air

import com.ritu.air.data.AqiCategory
import com.ritu.air.data.FeedState
import com.ritu.air.data.ForecastRepository
import com.ritu.air.data.adviceLine
import com.ritu.air.data.choosePoint
import com.ritu.air.data.formatDataUntil
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class FeedParsingTest {
    private val sample = File("src/main/assets/sample_forecast.json").readText()

    @Test fun bundledSampleParsesAsVersion1() {
        val s = ForecastRepository.parse(sample)
        assertTrue(s is FeedState.Ready)
        val feed = (s as FeedState.Ready).feed
        assertEquals(1, feed.version)
        assertEquals(7, feed.points.size)
        val gn = feed.points.first { it.id == "greater_noida" }
        assertEquals(313, gn.tomorrowAqi)
        assertEquals("Very Poor", gn.tomorrowCategory)
        assertTrue(gn.alert!!.isNotBlank())
    }

    @Test fun defaultPointIsFirstAlertThenGreaterNoida() {
        val feed = (ForecastRepository.parse(sample) as FeedState.Ready).feed
        assertEquals("greater_noida", choosePoint(feed, null)!!.id)
        assertEquals("noida", choosePoint(feed, "noida")!!.id)
        assertEquals("greater_noida", choosePoint(feed, "unknown_id")!!.id)
    }

    @Test fun noDataPointHasNoForecastAndUnknownFieldsAreIgnored() {
        val text = """{"version":1,"issued":"x","forecast_for":null,"truth_note":"t","future_field":{"a":1},
            "points":[{"id":"a","name":"A","status":"no data","today_aqi":null,"today_category":null,
            "tomorrow_aqi":null,"tomorrow_category":null,"alert":null,"data_until":null,"forecast_for":null,"extra":5}]}"""
        val feed = (ForecastRepository.parse(text) as FeedState.Ready).feed
        val p = feed.points.single()
        assertFalse(p.hasForecast)
        assertNull(p.tomorrowAqi)
        assertEquals("No forecast for this area right now.", adviceLine(p))
    }

    @Test fun otherVersionAsksForUpdate() {
        val s = ForecastRepository.parse("""{"version":2,"points":"changed"}""")
        assertTrue(s is FeedState.UnsupportedVersion)
        assertEquals(2, (s as FeedState.UnsupportedVersion).version)
    }

    @Test fun garbageNeverThrows() {
        assertTrue(ForecastRepository.parse("<html>oops</html>") is FeedState.Unavailable)
        assertTrue(ForecastRepository.parse("") is FeedState.Unavailable)
        assertTrue(ForecastRepository.parse("""{"version":1,"points":[{"name":"no id"}]}""") is FeedState.Unavailable)
    }

    @Test fun categoriesAndFormatting() {
        assertEquals(AqiCategory.GOOD, AqiCategory.fromAqi(50))
        assertEquals(AqiCategory.SATISFACTORY, AqiCategory.fromAqi(51))
        assertEquals(AqiCategory.VERY_POOR, AqiCategory.fromAqi(313))
        assertEquals(AqiCategory.SEVERE, AqiCategory.fromAqi(999))
        assertEquals("7:00 PM, 30 Nov", formatDataUntil("2026-11-30T19:00+05:30"))
        assertEquals("not-a-date", formatDataUntil("not-a-date"))
        assertNull(formatDataUntil(null))
    }
}
