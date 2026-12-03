package com.hayalnaft.attendance.data

import kotlin.math.max
import kotlin.math.min
import kotlin.math.round

/** How the month's exam and its daily grade make the month's final grade. */
object CalcMode {
    /** (exam + daily) ÷ 2, each taken out of the month's maximum. */
    const val AVERAGE = 0
    /** exam + daily, e.g. an exam out of 80 and a daily out of 20 for a month out of 100. */
    const val SUM = 1

    fun label(m: Int) = if (m == SUM) "جمع الامتحان واليومي" else "معدل الامتحان واليومي ÷ 2"
}

/**
 * Settings of the grade calculator of one monthly column: the days the month covers, the maximum of its exam and of
 * its daily grade, how the two are combined, and the marks taken off the daily grade per absent, late or escaped day.
 */
data class MonthCalcSettings(
    val columnId: Long,
    val from: String,
    val to: String,
    val examMax: Double,
    val dailyMax: Double,
    val mode: Int,
    val absentDeduction: Double,
    val lateDeduction: Double,
    val escapedDeduction: Double,
) {
    companion object {
        /** Defaults for a month out of [columnMax]: each part out of the month's maximum, 5% off per absence. */
        fun defaults(columnId: Long, columnMax: Double, from: String, to: String) = MonthCalcSettings(
            columnId, from, to, columnMax, columnMax, CalcMode.AVERAGE,
            absentDeduction = oneDecimal(columnMax * 0.05),
            lateDeduction = oneDecimal(columnMax * 0.02),
            escapedDeduction = oneDecimal(columnMax * 0.10),
        )

        private fun oneDecimal(x: Double) = round(x * 10) / 10.0
    }
}

/** The exam mark of a student for the month, and the daily grade the teacher typed instead of the calculated one. */
data class MonthCalcMark(val exam: Double?, val dailyOverride: Double?)

/** Days in the month on which the student was recorded absent, late or escaped (one status per day, the most serious). */
data class DayCounts(val absent: Int = 0, val late: Int = 0, val escaped: Int = 0, val excused: Int = 0) {
    companion object {
        val NONE = DayCounts()
    }
}

data class MonthCalcResult(
    /** Daily grade worked out from attendance and daily tests. */
    val autoDaily: Int,
    /** The daily grade used: the teacher's own if typed, otherwise [autoDaily]. */
    val daily: Double,
    val edited: Boolean,
    /** Final grade of the month out of the column maximum, or null while the exam mark is missing. */
    val final: Int?,
)

object MonthCalc {

    /**
     * Daily grade out of [MonthCalcSettings.dailyMax]: the average of the daily tests the student sat in the month
     * (full marks when there were none), less the deductions for absent, late and escaped days, never below zero.
     * Fractions are rounded up in the student's favour.
     */
    fun autoDaily(s: MonthCalcSettings, testFractions: List<Double>, days: DayCounts): Int {
        val base = if (testFractions.isEmpty()) s.dailyMax else testFractions.average() * s.dailyMax
        val off = days.absent * s.absentDeduction + days.late * s.lateDeduction + days.escaped * s.escapedDeduction
        return Grades.roundUp(min(s.dailyMax, max(0.0, base - off)))
    }

    fun final(s: MonthCalcSettings, columnMax: Double, exam: Double?, daily: Double): Int? {
        if (exam == null) return null
        val total = when (s.mode) {
            CalcMode.SUM -> exam + daily
            else -> {
                val e = if (s.examMax > 0) exam / s.examMax else 0.0
                val d = if (s.dailyMax > 0) daily / s.dailyMax else 0.0
                (e + d) / 2 * columnMax
            }
        }
        return Grades.roundUp(min(columnMax, max(0.0, total)))
    }

    fun result(s: MonthCalcSettings, columnMax: Double, mark: MonthCalcMark?, testFractions: List<Double>, days: DayCounts): MonthCalcResult {
        val auto = autoDaily(s, testFractions, days)
        val daily = mark?.dailyOverride ?: auto.toDouble()
        return MonthCalcResult(auto, daily, mark?.dailyOverride != null, final(s, columnMax, mark?.exam, daily))
    }
}
