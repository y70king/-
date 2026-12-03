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
 * The daily grade is worked out and typed out of [dailyInputMax] (e.g. 100), then converted to [dailyMax] (e.g. 20);
 * deductions are in marks of [dailyInputMax].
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
    /** Scale the daily grade is typed in; 0 means the same as [dailyMax]. */
    val dailyInputMax: Double = 0.0,
    /** Scale the exam mark is typed in (e.g. 100 in the monthly grades); 0 means the same as [examMax]. */
    val examInputMax: Double = 0.0,
) {
    val inputMax: Double get() = if (dailyInputMax > 0) dailyInputMax else dailyMax
    val examIn: Double get() = if (examInputMax > 0) examInputMax else examMax

    /** Converts an exam mark typed out of [examIn] to [examMax], e.g. 80 of 100 → 60 of 75. */
    fun toExam(input: Double): Double = if (examIn > 0) input / examIn * examMax else 0.0

    /** Converts a daily grade typed out of [inputMax] to [dailyMax]. */
    fun toDaily(input: Double): Double = if (inputMax > 0) input / inputMax * dailyMax else 0.0

    companion object {
        /**
         * Defaults for a month out of [columnMax]: the exam and the daily grade are typed out of the month's maximum
         * and added as 75% exam + 25% daily; 5% of the daily scale off per absence, 2% per late, 10% per escape.
         */
        fun defaults(columnId: Long, columnMax: Double, from: String, to: String) = MonthCalcSettings(
            columnId, from, to,
            examMax = oneDecimal(columnMax * 0.75),
            dailyMax = oneDecimal(columnMax * 0.25),
            mode = CalcMode.SUM,
            absentDeduction = oneDecimal(columnMax * 0.05),
            lateDeduction = oneDecimal(columnMax * 0.02),
            escapedDeduction = oneDecimal(columnMax * 0.10),
            dailyInputMax = columnMax,
            examInputMax = columnMax,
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
    /** Daily grade worked out from attendance and daily tests, out of the input scale. */
    val autoDaily: Int,
    /** The daily grade out of the input scale: the teacher's own if typed, otherwise [autoDaily]. */
    val dailyInput: Double,
    /** [dailyInput] converted to the daily maximum, rounded up. */
    val daily: Int,
    val edited: Boolean,
    /** Exam mark converted to the exam maximum, or null while missing. */
    val exam: Double?,
    /** Sum of the extra marks added to the month. */
    val extras: Double,
    /** Final grade of the month out of the column maximum, or null while the exam mark is missing. */
    val final: Int?,
)

object MonthCalc {

    /**
     * Daily grade out of [MonthCalcSettings.inputMax]: the average of the daily tests the student sat in the month
     * (full marks when there were none), less the deductions for absent, late and escaped days, never below zero.
     * Fractions are rounded up in the student's favour.
     */
    fun autoDaily(s: MonthCalcSettings, testFractions: List<Double>, days: DayCounts): Int {
        val top = s.inputMax
        val base = if (testFractions.isEmpty()) top else testFractions.average() * top
        val off = days.absent * s.absentDeduction + days.late * s.lateDeduction + days.escaped * s.escapedDeduction
        return Grades.roundUp(min(top, max(0.0, base - off)))
    }

    /**
     * Month grade from the exam (already converted to [MonthCalcSettings.examMax]) and the daily grade, plus any
     * extra marks, never above the month's maximum.
     */
    fun final(s: MonthCalcSettings, columnMax: Double, exam: Double?, daily: Double, extras: Double = 0.0): Int? {
        if (exam == null) return null
        val base = when (s.mode) {
            CalcMode.SUM -> exam + daily
            else -> {
                val e = if (s.examMax > 0) exam / s.examMax else 0.0
                val d = if (s.dailyMax > 0) daily / s.dailyMax else 0.0
                (e + d) / 2 * columnMax
            }
        }
        return Grades.roundUp(min(columnMax, max(0.0, base + extras)))
    }

    fun result(
        s: MonthCalcSettings, columnMax: Double, mark: MonthCalcMark?, testFractions: List<Double>, days: DayCounts,
        extras: Double = 0.0,
    ): MonthCalcResult {
        val auto = autoDaily(s, testFractions, days)
        val input = mark?.dailyOverride ?: auto.toDouble()
        val daily = Grades.roundUp(min(s.dailyMax, s.toDaily(input)))
        val exam = mark?.exam?.let { s.toExam(it) }
        return MonthCalcResult(
            auto, input, daily, mark?.dailyOverride != null, exam, extras,
            final(s, columnMax, exam, daily.toDouble(), extras),
        )
    }
}

/** Another grade added to a month in the calculator (e.g. activity or a project), out of [maxMark]. */
data class CalcExtra(val id: Long, val columnId: Long, val title: String, val maxMark: Double)

/** A student's mark in an extra grade, with the reason it was given. */
data class CalcExtraMark(val value: Double?, val note: String)
