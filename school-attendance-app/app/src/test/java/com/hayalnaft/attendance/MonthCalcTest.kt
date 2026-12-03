package com.hayalnaft.attendance

import androidx.test.core.app.ApplicationProvider
import com.hayalnaft.attendance.data.CalcMode
import com.hayalnaft.attendance.data.DailyTest
import com.hayalnaft.attendance.data.DayCounts
import com.hayalnaft.attendance.data.Db
import com.hayalnaft.attendance.data.GradeColumn
import com.hayalnaft.attendance.data.GradeRole
import com.hayalnaft.attendance.data.MonthCalc
import com.hayalnaft.attendance.data.MonthCalcMark
import com.hayalnaft.attendance.data.MonthCalcSettings
import com.hayalnaft.attendance.data.Status
import com.hayalnaft.attendance.util.Reports
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

class MonthCalcTest {
    private val s = MonthCalcSettings.defaults(1, 100.0, "2026-11-01", "2026-11-30")
    private val avg = s.copy(mode = CalcMode.AVERAGE, examMax = 100.0, dailyMax = 100.0, examInputMax = 0.0, dailyInputMax = 0.0)

    @Test
    fun defaultsAddExamOutOf75AndDailyOutOf25BothTypedOutOf100() {
        assertEquals(CalcMode.SUM, s.mode)
        assertEquals(100.0, s.examIn, 0.0)
        assertEquals(100.0, s.inputMax, 0.0)
        // 80 of 100 → 60, full daily 100 → 25.
        assertEquals(85, MonthCalc.result(s, 100.0, MonthCalcMark(80.0, null), emptyList(), DayCounts.NONE).final)
    }

    @Test
    fun onlyAttendanceGivesFullDailyGrade() {
        assertEquals(100, MonthCalc.autoDaily(s, emptyList(), DayCounts.NONE))
    }

    @Test
    fun dailyTestsAndAbsencesMakeTheDailyGrade() {
        // Tests 8/10 and 6/10 → 70, less 2 absences (5 each), 1 late (2) and 1 escape (10) → 48.
        val d = MonthCalc.autoDaily(s, listOf(0.8, 0.6), DayCounts(absent = 2, late = 1, escaped = 1, excused = 3))
        assertEquals(48, d)
        assertEquals(0, MonthCalc.autoDaily(s, emptyList(), DayCounts(absent = 30)))
    }

    @Test
    fun finalIsAverageOfExamAndDaily() {
        val r = MonthCalc.result(avg, 100.0, MonthCalcMark(exam = 71.0, dailyOverride = null), emptyList(), DayCounts.NONE)
        assertEquals(86, r.final) // (71 + 100) / 2 = 85.5 rounds up
        assertFalse(r.edited)
        val edited = MonthCalc.result(avg, 100.0, MonthCalcMark(exam = 71.0, dailyOverride = 90.0), emptyList(), DayCounts.NONE)
        assertEquals(81, edited.final)
        assertTrue(edited.edited)
        assertNull(MonthCalc.result(avg, 100.0, null, emptyList(), DayCounts.NONE).final)
    }

    @Test
    fun dailyTypedOutOf100IsConvertedToTheChosenMark() {
        // Daily typed out of 100, counting out of 20, in a month out of 100 with the exam out of 80 (sum).
        val t = s.copy(mode = CalcMode.SUM, examMax = 80.0, examInputMax = 0.0, dailyMax = 20.0, dailyInputMax = 100.0)
        val typed = MonthCalc.result(t, 100.0, MonthCalcMark(60.0, 85.0), emptyList(), DayCounts.NONE)
        assertEquals(85.0, typed.dailyInput, 0.0)
        assertEquals(17, typed.daily)
        assertEquals(77, typed.final)
        // Calculated daily: 100 less 2 absences of 5 = 90 → 18.
        val auto = MonthCalc.result(t, 100.0, MonthCalcMark(60.0, null), emptyList(), DayCounts(absent = 2))
        assertEquals(90, auto.autoDaily)
        assertEquals(18, auto.daily)
        assertEquals(78, auto.final)
    }

    @Test
    fun examOutOf100BecomesOutOf75AndExtrasAreAdded() {
        val t = s.copy(mode = CalcMode.SUM, examInputMax = 100.0, examMax = 75.0, dailyMax = 25.0)
        val r = MonthCalc.result(t, 100.0, MonthCalcMark(80.0, null), emptyList(), DayCounts.NONE, extras = 3.0)
        assertEquals(60.0, r.exam!!, 1e-9) // 80 of 100 → 60 of 75
        assertEquals(25, r.daily)
        assertEquals(88, r.final) // 60 + 25 + 3
        // Never above the month's maximum.
        val top = MonthCalc.result(t, 100.0, MonthCalcMark(100.0, null), emptyList(), DayCounts.NONE, extras = 5.0)
        assertEquals(100, top.final)
    }

    @Test
    fun sumModeAddsExamAndDaily() {
        val sum = s.copy(mode = CalcMode.SUM, examMax = 80.0, dailyMax = 20.0, absentDeduction = 1.0, examInputMax = 0.0, dailyInputMax = 0.0)
        val r = MonthCalc.result(sum, 100.0, MonthCalcMark(60.0, null), emptyList(), DayCounts(absent = 3))
        assertEquals(17, r.autoDaily)
        assertEquals(77, r.final)
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class MonthCalcDbTest {
    @Test
    fun countsDaysAndTakesColumnMarksAsExam() {
        val ctx = ApplicationProvider.getApplicationContext<android.content.Context>()
        ctx.getDatabasePath(Db.NAME).delete()
        val db = Db(ctx)
        val sid = db.schools().first().id
        val cls = db.classes(sid).first()
        val a = db.addStudent(sid, cls.id, "أحمد", "")
        val b = db.addStudent(sid, cls.id, "علي", "")
        val math = db.addSubject(sid, "الرياضيات")
        val col = db.saveGradeColumn(GradeColumn(0, cls.id, math, "الشهر الأول", GradeRole.S1, 100.0, 0))
        db.setColumnMark(col, a, 70.0)
        // Absent in the roll call and in the lesson the same day counts once; escaped wins over late.
        db.setStatus(a, "2026-11-03", 0, Status.ABSENT)
        db.setStatus(a, "2026-11-03", math, Status.ABSENT)
        db.setStatus(a, "2026-11-04", 0, Status.LATE)
        db.setStatus(a, "2026-11-04", math, Status.ESCAPED)
        db.setStatus(a, "2026-12-01", 0, Status.ABSENT) // outside the month
        db.setStatus(b, "2026-11-05", 0, Status.PRESENT)
        val counts = db.dayCounts(cls.id, math, "2026-11-01", "2026-11-30")
        assertEquals(DayCounts(absent = 1, escaped = 1), counts[a])
        assertEquals(DayCounts.NONE, counts[b])

        val column = db.gradeColumns(cls.id, math).single()
        val s = db.monthCalc(column, "2026-11-01", "2026-11-30")
            .copy(mode = CalcMode.AVERAGE, examMax = 100.0, dailyMax = 100.0, examInputMax = 0.0, dailyInputMax = 0.0)
            .also { db.saveMonthCalc(it) }
        assertEquals(70.0, db.monthCalcMarks(col)[a]?.exam)
        val t = db.saveDailyTest(DailyTest(0, cls.id, math, "2026-11-10", "", 10.0))
        db.setDailyMark(t, b, 6.0)
        db.setCalcExam(col, b, 50.0)
        val rows = Reports.monthCalcRows(db, db.students(sid, cls.id), cls, db.subjects(sid).single(), column, s)
        val ra = rows.first { it.student.id == a }
        assertEquals(85, ra.result.autoDaily) // 100 - 5 (absent) - 10 (escaped)
        assertEquals(78, ra.result.final) // (70 + 85) / 2 = 77.5
        val rb = rows.first { it.student.id == b }
        assertEquals(60, rb.result.autoDaily)
        assertEquals(55, rb.result.final)
        db.setCalcDaily(col, b, 80.0)
        assertEquals(80.0, db.monthCalcMarks(col)[b]?.dailyOverride)
        assertEquals(50.0, db.monthCalcMarks(col)[b]?.exam)
        // Settings are kept once made.
        db.saveMonthCalc(s.copy(absentDeduction = 2.0))
        assertEquals(2.0, db.monthCalc(column, "2026-12-01", "2026-12-31").absentDeduction, 0.0)
        assertEquals(1, db.studentStats(a)!!.escaped)
        // Extra grades with a reason count in the month's grade.
        val extra = db.saveCalcExtra(com.hayalnaft.attendance.data.CalcExtra(0, col, "نشاط", 5.0))
        db.setCalcExtraMark(extra, a, 4.0, "مشاركة بمسابقة")
        val withExtra = Reports.monthCalcRows(db, db.students(sid, cls.id), cls, db.subjects(sid).single(), column, db.monthCalc(column, "", ""))
        assertEquals("مشاركة بمسابقة", withExtra.first { it.student.id == a }.extras[extra]?.note)
        assertEquals(4.0, withExtra.first { it.student.id == a }.result.extras, 0.0)
        // A mark typed later in the monthly grades fills a missing exam in the calculator.
        val c = db.addStudent(sid, cls.id, "حسن", "")
        db.setColumnMark(col, c, 90.0)
        db.monthCalc(column, "", "")
        assertEquals(90.0, db.monthCalcMarks(col)[c]?.exam)
        db.close()
    }
}
