package com.hayalnaft.attendance

import androidx.activity.compose.setContent
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import com.hayalnaft.attendance.data.MonthCalcSettings
import com.hayalnaft.attendance.ui.CalcSettingsDialog
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w400dp-h860dp-xxhdpi")
/** The calculator settings dialog settles on a phone-sized screen (narrow labelled fields once made layout loop). */
class CalcSettingsDialogTest {
    @get:Rule val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun opens() {
        rule.runOnUiThread { rule.activity.setContent { CalcSettingsDialog(MonthCalcSettings.defaults(1, 20.0, "2026-11-01", "2026-11-30"), 20.0, {}, {}) } }
        rule.onNodeWithText("إعدادات حساب الشهر").assertExists()
    }
}
