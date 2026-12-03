package com.hayalnaft.attendance.util

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.text.Layout
import com.hayalnaft.attendance.data.DateRange
import com.hayalnaft.attendance.data.Db
import com.hayalnaft.attendance.data.EventType
import com.hayalnaft.attendance.data.GradeColumn
import com.hayalnaft.attendance.data.GradeRole
import com.hayalnaft.attendance.data.SubjectGrades
import com.hayalnaft.attendance.data.GradeResult
import com.hayalnaft.attendance.data.Grades
import com.hayalnaft.attendance.data.LessonPlan
import com.hayalnaft.attendance.data.School
import com.hayalnaft.attendance.data.SchoolClass
import com.hayalnaft.attendance.data.Student
import com.hayalnaft.attendance.data.Subject
import java.io.File

/** Builds the printable PDF documents and the plain-text parent report. */
object Reports {

    fun logoFile(context: Context) = File(context.filesDir, "logo.png")

    private fun logo(context: Context): Bitmap? = logoFile(context).takeIf { it.exists() }?.let { BitmapFactory.decodeFile(it.path) }

    private fun PdfBuilder.header(context: Context, school: School, title: String, subtitle: String? = null) =
        schoolHeader(school, title, subtitle, logo(context))

    private fun fmt(v: Double?): String = when {
        v == null -> ""
        v == Math.floor(v) -> v.toLong().toString()
        else -> v.toString()
    }

    private fun fmt(v: Int?) = v?.toString() ?: ""

    /** A student's Iraqi result in one subject from that subject's columns and marks. */
    fun result(grades: SubjectGrades?, studentId: Long, school: School, cls: SchoolClass): GradeResult {
        val g = grades ?: SubjectGrades.EMPTY
        return Grades.compute(g.columns, g.of(studentId), school.maxMark, school.exemptMark, cls.ministerial)
    }

    /** The grade a student finally holds in a subject: the final grade when known, otherwise the annual effort. */
    private fun bestGrade(r: GradeResult) = r.finalGrade ?: r.annual

    /**
     * Full grade sheet of one subject for one class: every column the teacher added (with its maximum),
     * semester averages after each semester's months, then annual effort, final grade and result.
     */
    fun subjectSheetDoc(db: Db, school: School, cls: SchoolClass, subject: Subject): ReportDoc {
        val students = db.students(school.id, cls.id)
        val g = db.subjectGrades(cls.id, subject.id)
        val results = students.map { result(g, it.id, school, cls) }
        // Each entry: header and the cell value for a student (by row index).
        val cols = mutableListOf<Pair<String, (Int) -> String>>()
        cols += "ت" to { i -> "${i + 1}" }
        cols += "اسم الطالب" to { i -> students[i].name }
        fun add(role: String) = g.columns.filter { it.role == role }.forEach { c ->
            cols += "${c.title}\n(${fmt(c.maxMark)})" to { i ->
                if (role == GradeRole.FINAL && results[i].exempt) "معفى" else fmt(g.marks[c.id]?.get(students[i].id))
            }
        }
        add(GradeRole.S1)
        if (g.columns.any { it.role == GradeRole.S1 }) cols += "معدل الفصل الأول" to { i -> fmt(results[i].semester1) }
        add(GradeRole.MID)
        add(GradeRole.S2)
        if (g.columns.any { it.role == GradeRole.S2 }) cols += "معدل الفصل الثاني" to { i -> fmt(results[i].semester2) }
        cols += "السعي السنوي" to { i -> fmt(results[i].annual) }
        add(GradeRole.FINAL)
        cols += "الدرجة النهائية" to { i -> fmt(results[i].finalGrade) }
        cols += "النتيجة" to { i -> results[i].status }
        val rows = students.indices.map { i -> cols.map { it.second(i) } }
        val exempt = results.count { it.exempt }
        val graded = results.count { it.finalGrade != null }
        val passed = results.count { it.status == "ناجح" || it.exempt }
        return ReportDoc(
            fileName = "كشف ${subject.name} ${cls.title}",
            title = "كشف درجات مادة ${subject.name}",
            subtitle = "${cls.title}${roomText(cls)}",
            landscape = true,
            blocks = listOf(
                Block.Table(
                    cols.map { it.first }, rows, listOf(0.5f, 3.2f) + List(cols.size - 2) { 1f },
                    small = cols.size > 14,
                    tint = { r, c -> statusColor(results[r].status).takeIf { c == cols.lastIndex } },
                ),
                Block.Para(
                    "عدد الطلاب: ${students.size}   •   المعفون: $exempt   •   الناجحون: $passed من $graded   •   " +
                        "تُحسب كل درجة كنسبة من درجتها العظمى ثم تُحوَّل إلى ${school.maxMark}.",
                    bold = true,
                ),
            ),
            signatures = listOf("مدرس المادة", "مدير المدرسة"),
        )
    }

    fun subjectSheet(context: Context, db: Db, school: School, cls: SchoolClass, subject: Subject): File =
        pdf(context, school, subjectSheetDoc(db, school, cls, subject))

    /**
     * A sheet for one mark of a class: a single daily test or a single monthly grade.
     * Shows each student's mark and percentage, with the highest, lowest, average and pass count.
     */
    private fun singleMarkDoc(
        school: School, cls: SchoolClass, students: List<Student>, marks: Map<Long, Double>,
        max: Double, title: String, fileName: String, subtitle: String,
    ): ReportDoc {
        val given = students.mapNotNull { marks[it.id] }
        val pass = max / 2
        val rows = students.mapIndexed { i, s ->
            val m = marks[s.id]
            listOf(
                "${i + 1}", s.name, fmt(m),
                m?.let { "${Math.round(it * 100 / max)}%" } ?: "",
                when {
                    m == null -> "لم يُختبر"
                    m >= pass -> "ناجح"
                    else -> "راسب"
                },
            )
        }
        val blocks = mutableListOf<Block>()
        if (given.isNotEmpty()) {
            blocks += Block.Stats(
                listOf(
                    Triple("عدد المختبرين", "${given.size} من ${students.size}", PdfBuilder.NAVY),
                    Triple("المعدل", fmt(Math.round(given.average() * 10) / 10.0), PdfBuilder.GOLD),
                    Triple("أعلى درجة", fmt(given.max()), PdfBuilder.GREEN),
                    Triple("أدنى درجة", fmt(given.min()), PdfBuilder.RED),
                    Triple("الناجحون", "${given.count { it >= pass }}", PdfBuilder.GREEN),
                )
            )
        }
        blocks += Block.Table(
            listOf("ت", "اسم الطالب", "الدرجة (من ${fmt(max)})", "النسبة", "النتيجة"),
            rows,
            listOf(0.5f, 3f, 1.2f, 1f, 1f),
            tint = { r, c ->
                if (c == 4) when (rows[r][4]) {
                    "ناجح" -> 0x332E7D32
                    "راسب" -> 0x33C62828
                    else -> null
                } else null
            },
        )
        return ReportDoc(fileName, title, subtitle, landscape = false, blocks = blocks, signatures = listOf("مدرس المادة"))
    }

    /** Sheet for one daily test (e.g. a single quiz). */
    fun dailyTestDoc(db: Db, school: School, cls: SchoolClass, subject: Subject, test: com.hayalnaft.attendance.data.DailyTest): ReportDoc {
        val name = test.title.ifBlank { "درجة يومية" }
        return singleMarkDoc(
            school, cls, db.students(school.id, cls.id), db.dailyMarks(cls.id, subject.id)[test.id] ?: emptyMap(), test.maxMark,
            title = "$name — ${subject.name}",
            fileName = "$name ${subject.name} ${cls.title} ${test.date}",
            subtitle = "${cls.title} • ${Dates.pretty(test.date)}",
        )
    }

    /** Sheet for one grade column (e.g. the first month only), out of that column's maximum. */
    fun gradeColumnDoc(db: Db, school: School, cls: SchoolClass, subject: Subject, column: GradeColumn): ReportDoc {
        val marks = db.subjectGrades(cls.id, subject.id).marks[column.id] ?: emptyMap()
        return singleMarkDoc(
            school, cls, db.students(school.id, cls.id), marks, column.maxMark,
            title = "درجات ${column.title} — ${subject.name}",
            fileName = "${column.title} ${subject.name} ${cls.title}",
            subtitle = cls.title,
        )
    }

    /** Every daily grade of a class in one subject, with each student's daily average. */
    fun dailySheetDoc(db: Db, school: School, cls: SchoolClass, subject: Subject): ReportDoc {
        val students = db.students(school.id, cls.id)
        val tests = db.dailyTests(cls.id, subject.id)
        val marks = db.dailyMarks(cls.id, subject.id)
        val headers = listOf("ت", "اسم الطالب") +
            tests.map { t -> "${t.title.ifBlank { "يومي" }}\n${Dates.short(t.date)} (${fmt(t.maxMark)})" } +
            "المعدل اليومي (من ${school.maxMark})"
        val pass = school.maxMark / 2.0
        val averages = students.map { s ->
            com.hayalnaft.attendance.data.dailyAverage(
                tests.mapNotNull { t -> marks[t.id]?.get(s.id)?.takeIf { t.maxMark > 0 }?.let { it / t.maxMark } },
                school.maxMark,
            )
        }
        val rows = students.mapIndexed { i, s ->
            listOf("${i + 1}", s.name) + tests.map { t -> fmt(marks[t.id]?.get(s.id)) } + fmt(averages[i])
        }
        return ReportDoc(
            fileName = "الدرجات اليومية ${subject.name} ${cls.title}",
            title = "كشف الدرجات اليومية — ${subject.name}",
            subtitle = "${cls.title}${roomText(cls)}",
            landscape = tests.size > 5,
            blocks = listOf(
                Block.Table(
                    headers, rows, listOf(0.5f, 3f) + tests.map { 1f } + 1.3f,
                    small = tests.size > 10,
                    tint = { r, c ->
                        if (c == headers.lastIndex) averages[r]?.let { if (it >= pass) 0x332E7D32 else 0x33C62828 } else null
                    },
                ),
                Block.Para("عدد الدرجات اليومية: ${tests.size}. المعدل اليومي محسوب كنسبة من الدرجة العظمى لكل اختبار، ومنفصل عن درجات الأشهر."),
            ),
            signatures = listOf("مدرس المادة", "مدير المدرسة"),
        )
    }

    /** One student's line in the monthly grade calculator. */
    data class CalcRow(
        val student: Student,
        val days: com.hayalnaft.attendance.data.DayCounts,
        /** Daily tests the student sat in the month, and their average out of the daily maximum. */
        val tests: Int,
        val testAverage: Int?,
        val mark: com.hayalnaft.attendance.data.MonthCalcMark?,
        val result: com.hayalnaft.attendance.data.MonthCalcResult,
        /** Extra id → the student's mark and reason. */
        val extras: Map<Long, com.hayalnaft.attendance.data.CalcExtraMark> = emptyMap(),
    )

    /** Daily grade and final grade of every student for a month, from attendance, daily tests and the exam mark. */
    fun monthCalcRows(
        db: Db, students: List<Student>, cls: SchoolClass, subject: Subject, column: GradeColumn,
        s: com.hayalnaft.attendance.data.MonthCalcSettings,
    ): List<CalcRow> {
        val tests = db.dailyTests(cls.id, subject.id).filter { it.date in s.from..s.to && it.maxMark > 0 }
        val marks = db.dailyMarks(cls.id, subject.id)
        val days = db.dayCounts(cls.id, subject.id, s.from, s.to)
        val calc = db.monthCalcMarks(column.id)
        val extraMarks = db.calcExtraMarks(column.id)
        return students.map { st ->
            val fractions = tests.mapNotNull { t -> marks[t.id]?.get(st.id)?.let { it / t.maxMark } }
            val d = days[st.id] ?: com.hayalnaft.attendance.data.DayCounts.NONE
            val mine = extraMarks.mapNotNull { (id, byStudent) -> byStudent[st.id]?.let { id to it } }.toMap()
            CalcRow(
                st, d, fractions.size,
                if (fractions.isEmpty()) null else Grades.roundUp(fractions.average() * s.inputMax),
                calc[st.id],
                com.hayalnaft.attendance.data.MonthCalc.result(
                    s, column.maxMark, calc[st.id], fractions, d, mine.values.sumOf { it.value ?: 0.0 },
                ),
                mine,
            )
        }
    }

    /** The calculator sheet of a month: exam, attendance, daily grade and final grade of each student. */
    fun monthCalcDoc(db: Db, school: School, cls: SchoolClass, subject: Subject, column: GradeColumn): ReportDoc {
        val s = db.monthCalc(column, Dates.monthStart(), Dates.today())
        val rows = monthCalcRows(db, db.students(school.id, cls.id), cls, subject, column, s)
        val pass = column.maxMark / 2.0
        val scaled = s.inputMax != s.dailyMax
        val examScaled = s.examIn != s.examMax
        val extras = db.calcExtras(column.id)
        val headers = listOf("ت", "اسم الطالب", "غياب", "تأخر", "هروب", "الاختبارات اليومية") +
            (if (examScaled) listOf("الامتحان (${fmt(s.examIn)})") else emptyList()) +
            listOf("الامتحان (${fmt(s.examMax)})") +
            (if (scaled) listOf("اليومي (${fmt(s.inputMax)})") else emptyList()) +
            listOf("اليومي (${fmt(s.dailyMax)})") +
            extras.map { "${it.title} (${fmt(it.maxMark)})" } +
            listOf("درجة ${column.title} (${fmt(column.maxMark)})")
        return ReportDoc(
            fileName = "حاسبة ${column.title} ${subject.name} ${cls.title}",
            title = "درجات ${column.title} مع اليومي — ${subject.name}",
            subtitle = "${cls.title}${roomText(cls)} • من ${Dates.display(s.from)} إلى ${Dates.display(s.to)}",
            landscape = true,
            blocks = listOf(
                Block.Table(
                    headers,
                    rows.mapIndexed { i, r ->
                        listOf(
                            "${i + 1}", r.student.name, "${r.days.absent}", "${r.days.late}", "${r.days.escaped}",
                            r.testAverage?.let { "$it (${r.tests})" } ?: "-",
                        ) + (if (examScaled) listOf(fmt(r.mark?.exam)) else emptyList()) +
                            listOf(fmt(r.result.exam?.let { Math.round(it * 10) / 10.0 })) +
                            (if (scaled) listOf(fmt(r.result.dailyInput)) else emptyList()) +
                            listOf(fmt(r.result.daily)) +
                            extras.map { e -> fmt(r.extras[e.id]?.value) } +
                            listOf(fmt(r.result.final))
                    },
                    listOf(0.5f, 3f, 0.8f, 0.8f, 0.8f, 1.3f) + (if (examScaled) listOf(1.2f) else emptyList()) + 1.2f +
                        (if (scaled) listOf(1.2f) else emptyList()) + 1.2f + extras.map { 1.1f } + 1.4f,
                    tint = { r, c ->
                        if (c == headers.lastIndex) rows[r].result.final?.let { if (it >= pass) 0x332E7D32 else 0x33C62828 } else null
                    },
                ),
                *notesBlocks(rows, extras),
                Block.Para(
                    "طريقة الحساب: ${com.hayalnaft.attendance.data.CalcMode.label(s.mode)}. اليومي = معدل الاختبارات اليومية " +
                        "(كاملة إذا لم توجد اختبارات) من ${fmt(s.inputMax)} مطروحاً منه ${fmt(s.absentDeduction)} لكل يوم غياب و${fmt(s.lateDeduction)} لكل تأخر " +
                        "و${fmt(s.escapedDeduction)} لكل هروب" + (if (scaled) "، ثم يُحوَّل إلى ${fmt(s.dailyMax)}." else "."),
                ),
            ),
            signatures = listOf("مدرس المادة", "مدير المدرسة"),
        )
    }

    /** Reasons the teacher gave for extra marks, one line per student and grade. */
    private fun notesBlocks(rows: List<CalcRow>, extras: List<com.hayalnaft.attendance.data.CalcExtra>): Array<Block> {
        val lines = rows.flatMap { r ->
            extras.mapNotNull { e -> r.extras[e.id]?.takeIf { it.note.isNotBlank() }?.let { listOf(r.student.name, e.title, fmt(it.value), it.note) } }
        }
        if (lines.isEmpty()) return emptyArray()
        return arrayOf(
            Block.Heading("سبب الدرجات المضافة"),
            Block.Table(listOf("اسم الطالب", "الدرجة", "القيمة", "السبب"), lines, listOf(2.5f, 1.5f, 0.8f, 4f)),
        )
    }

    /** All subjects of a class side by side with the general average. */
    fun classSheetDoc(db: Db, school: School, cls: SchoolClass): ReportDoc {
        val students = db.students(school.id, cls.id)
        val subjects = db.subjects(school.id)
        val grades = db.classGrades(cls.id)
        val headers = listOf("ت", "اسم الطالب") + subjects.map { it.name } + listOf("المعدل", "النتيجة")
        val pass = Grades.roundUp(school.maxMark / 2.0)
        val rows = students.mapIndexed { i, s ->
            val marks = subjects.map { sub -> bestGrade(result(grades[sub.id], s.id, school, cls)) }
            val known = marks.filterNotNull()
            val avg = if (known.isEmpty()) null else Grades.roundUp(known.sum().toDouble() / known.size)
            val failed = known.count { it < pass }
            val res = when {
                known.isEmpty() -> ""
                failed == 0 -> "ناجح"
                else -> "مكمل في $failed"
            }
            listOf("${i + 1}", s.name) + marks.map { fmt(it) } + listOf(fmt(avg), res)
        }
        return ReportDoc(
            fileName = "الكشف الشامل ${cls.title}",
            title = "الكشف الشامل لدرجات الطلاب",
            subtitle = "${cls.title}${roomText(cls)}",
            landscape = true,
            blocks = listOf(
                Block.Table(
                    headers, rows, listOf(0.5f, 3f) + subjects.map { 1f } + listOf(1f, 1.2f),
                    small = subjects.size > 9,
                    tint = { r, c ->
                        val cell = rows[r][c]
                        when {
                            c == rows[r].lastIndex -> statusColor(if (cell.startsWith("مكمل")) "مكمل" else cell)
                            c in 2 until 2 + subjects.size -> cell.toIntOrNull()?.takeIf { it < pass }?.let { 0x22C62828 }
                            else -> null
                        }
                    },
                ),
                Block.Para("الدرجة المعتمدة لكل مادة هي الدرجة النهائية إن وجدت وإلا السعي السنوي. الدرجات الملونة بالأحمر دون درجة النجاح ($pass)."),
            ),
            signatures = listOf("مرشد الصف", "مدير المدرسة"),
        )
    }

    fun classSheet(context: Context, db: Db, school: School, cls: SchoolClass): File = pdf(context, school, classSheetDoc(db, school, cls))

    /** Everything known about one student over a period: attendance, activity, behaviour, grades and notes. */
    fun studentReportDoc(db: Db, school: School, cls: SchoolClass, student: Student, range: DateRange = DateRange.ALL): ReportDoc {
        val blocks = mutableListOf<Block>()
        blocks += Block.Table(
            listOf("اسم الطالب", "الصف والشعبة", "رقم ولي الأمر", "فترة التقرير"),
            listOf(listOf(student.name, cls.title, student.phone, Periods.describe(range))),
            listOf(2f, 1.4f, 1.3f, 2.2f),
        )
        val st = db.studentStats(student.id, range)
        val t = db.eventTotals(student.id, range)
        blocks += Block.Stats(
            listOf(
                Triple("نسبة الحضور", st?.attendanceRate?.let { "$it%" } ?: "-", rateColor(st?.attendanceRate)),
                Triple("أيام الغياب", "${st?.absent ?: 0}", PdfBuilder.RED),
                Triple("نقاط النشاط", "${t.points}", PdfBuilder.GOLD),
                Triple("سلوك جيد / مشاغب", "${t.good} / ${t.bad}", PdfBuilder.NAVY),
            )
        )
        blocks += Block.Heading("الحضور والغياب")
        blocks += Block.Table(
            listOf("حضور", "غياب", "تأخر", "إجازة", "هروب"),
            listOf(listOf(fmt(st?.present), fmt(st?.absent), fmt(st?.late), fmt(st?.excused), fmt(st?.escaped))),
            listOf(1f, 1f, 1f, 1f, 1f),
        )
        val missed = db.history(student.id, range).filter { it.status != com.hayalnaft.attendance.data.Status.PRESENT }.take(30)
        if (missed.isNotEmpty()) {
            blocks += Block.Table(
                listOf("التاريخ", "الحصة", "الحالة"),
                missed.map { listOf(Dates.pretty(it.date), it.subjectName ?: "التعداد اليومي", statusText(it.status)) },
                listOf(2f, 2f, 1.2f),
                tint = { r, c -> if (c == 2) statusTint(missed[r].status) else null },
            )
        }
        val subjects = db.subjects(school.id)
        val grades = db.studentGrades(student.id)
        if (subjects.isNotEmpty() && (grades.isNotEmpty() || db.studentDailyScores(student.id).isNotEmpty())) {
            blocks += Block.Heading("الدرجات")
            val daily = db.studentDailyScores(student.id)
            blocks += Block.Table(
                listOf("المادة", "المعدل اليومي", "الفصل الأول", "نصف السنة", "الفصل الثاني", "السعي السنوي", "الدرجة النهائية", "النتيجة"),
                subjects.map { sub ->
                    val r = result(grades[sub.id], student.id, school, cls)
                    listOf(
                        sub.name, fmt(com.hayalnaft.attendance.data.dailyAverage(daily[sub.id] ?: emptyList(), school.maxMark)),
                        fmt(r.semester1), fmt(r.mid), fmt(r.semester2), fmt(r.annual), fmt(r.finalGrade), r.status,
                    )
                },
                listOf(2f, 1f, 1f, 1f, 1f, 1f, 1.1f, 1f),
            )
        }
        val notes = db.events(student.id, range).filter { it.note.isNotBlank() || it.type != EventType.POINTS }.take(20)
        if (notes.isNotEmpty()) {
            blocks += Block.Heading("الملاحظات والسلوك")
            blocks += Block.Table(
                listOf("التاريخ", "النوع", "الملاحظة"),
                notes.map { listOf(Dates.display(it.date), eventLabel(it.type, it.points), it.note) },
                listOf(1.2f, 1.2f, 4f),
            )
        }
        return ReportDoc(
            fileName = "تقرير ${student.name} ${range.label}",
            title = "تقرير الطالب",
            subtitle = student.name,
            landscape = false,
            blocks = blocks,
            signatures = listOf("المدرس / المرشد", "مدير المدرسة"),
        )
    }

    fun studentReport(
        context: Context, db: Db, school: School, cls: SchoolClass, student: Student, range: DateRange = DateRange.ALL,
    ): File = pdf(context, school, studentReportDoc(db, school, cls, student, range))

    /** A class over a period: summary boxes, every student's attendance, activity and average, and highlights. */
    fun classReportDoc(db: Db, school: School, cls: SchoolClass, range: DateRange): ReportDoc {
        val stats = db.stats(school.id, cls.id, range).sortedBy { it.student.id }
        val totals = db.classEventTotals(cls.id, range)
        val subjects = db.subjects(school.id)
        val grades = db.classGrades(cls.id)
        val averages = stats.associate { st ->
            val marks = subjects.mapNotNull { sub -> result(grades[sub.id], st.student.id, school, cls).let(::bestGrade) }
            st.student.id to (if (marks.isEmpty()) null else Grades.roundUp(marks.sum().toDouble() / marks.size))
        }
        val recorded = stats.sumOf { it.recorded }
        val attended = stats.sumOf { it.present + it.late + it.excused }
        val rate = if (recorded == 0) null else Math.round(attended * 100f / recorded)
        val blocks = mutableListOf<Block>()
        blocks += Block.Stats(
            listOf(
                Triple("عدد الطلاب", "${stats.size}", PdfBuilder.NAVY),
                Triple("نسبة الحضور العامة", rate?.let { "$it%" } ?: "-", rateColor(rate)),
                Triple("مجموع الغيابات", "${stats.sumOf { it.absent }}", PdfBuilder.RED),
                Triple("مجموع التأخر", "${stats.sumOf { it.late }}", Color.rgb(239, 108, 0)),
                Triple("مجموع الهروب", "${stats.sumOf { it.escaped }}", Color.rgb(123, 31, 162)),
                Triple("نقاط النشاط", "${totals.values.sumOf { it.points }}", PdfBuilder.GOLD),
            )
        )
        val rows = stats.mapIndexed { i, st ->
            val t = totals[st.student.id]
            listOf(
                "${i + 1}", st.student.name, "${st.present}", "${st.absent}", "${st.late}", "${st.excused}", "${st.escaped}",
                st.attendanceRate?.let { "$it%" } ?: "-", "${t?.points ?: 0}", "${t?.good ?: 0}", "${t?.bad ?: 0}",
                fmt(averages[st.student.id]),
            )
        }
        blocks += Block.Table(
            listOf("ت", "اسم الطالب", "حضور", "غياب", "تأخر", "إجازة", "هروب", "نسبة الحضور", "نقاط النشاط", "سلوك جيد", "مشاغب", "معدل الدرجات"),
            rows,
            listOf(0.5f, 3f, 0.9f, 0.9f, 0.9f, 0.9f, 0.9f, 1.1f, 1.1f, 1f, 0.9f, 1.1f),
            tint = { r, c ->
                when (c) {
                    7 -> stats[r].attendanceRate?.let { lightTint(rateColor(it)) }
                    3 -> if (stats[r].absent > 0) 0x22C62828 else null
                    6 -> if (stats[r].escaped > 0) 0x227B1FA2 else null
                    else -> null
                }
            },
        )
        val mostAbsent = stats.filter { it.absent > 0 }.sortedByDescending { it.absent }.take(5)
        val mostActive = stats.map { it.student to (totals[it.student.id]?.points ?: 0) }.filter { it.second > 0 }
            .sortedByDescending { it.second }.take(5)
        if (mostAbsent.isNotEmpty() || mostActive.isNotEmpty()) {
            blocks += Block.Heading("أبرز الملاحظات")
            if (mostActive.isNotEmpty()) {
                blocks += Block.Para("الأكثر نشاطاً: " + mostActive.joinToString("، ") { "${it.first.name} (${it.second})" })
            }
            if (mostAbsent.isNotEmpty()) {
                blocks += Block.Para("الأكثر غياباً: " + mostAbsent.joinToString("، ") { "${it.student.name} (${it.absent})" })
            }
        }
        return ReportDoc(
            fileName = "تقرير ${cls.title} ${range.label}",
            title = "تقرير الصف ${cls.title}",
            subtitle = Periods.describe(range),
            landscape = true,
            blocks = blocks,
            signatures = listOf("مرشد الصف", "مدير المدرسة"),
        )
    }

    fun classReport(context: Context, db: Db, school: School, cls: SchoolClass, range: DateRange): File =
        pdf(context, school, classReportDoc(db, school, cls, range))

    /** Renders a report as an A4 PDF with the school header. */
    fun pdf(context: Context, school: School, doc: ReportDoc): File {
        val pdf = PdfBuilder(landscape = doc.landscape)
        pdf.header(context, school, doc.title, doc.subtitle)
        for (b in doc.blocks) when (b) {
            is Block.Heading -> pdf.heading(b.text)
            is Block.Para -> pdf.text(b.text, 10.5f, b.bold)
            is Block.Stats -> pdf.statBoxes(b.items)
            is Block.Table -> pdf.table(b.headers, b.rows, b.weights, size = if (b.small) 8f else 9.5f, cellColor = b.tint)
        }
        pdf.signatures(*doc.signatures.toTypedArray())
        return pdf.save(PdfFiles.file(context, doc.fileName))
    }

    private fun rateColor(rate: Int?): Int = when {
        rate == null -> Color.GRAY
        rate >= 90 -> PdfBuilder.GREEN
        rate >= 75 -> Color.rgb(239, 108, 0)
        else -> PdfBuilder.RED
    }

    private fun lightTint(c: Int) = Color.argb(45, Color.red(c), Color.green(c), Color.blue(c))

    private fun statusText(s: Int) = when (s) {
        com.hayalnaft.attendance.data.Status.ABSENT -> "غائب"
        com.hayalnaft.attendance.data.Status.LATE -> "متأخر"
        com.hayalnaft.attendance.data.Status.EXCUSED -> "مجاز"
        com.hayalnaft.attendance.data.Status.ESCAPED -> "هارب"
        else -> "حاضر"
    }

    private fun statusTint(s: Int): Int? = when (s) {
        com.hayalnaft.attendance.data.Status.ABSENT -> 0x33C62828
        com.hayalnaft.attendance.data.Status.LATE -> 0x33EF6C00
        com.hayalnaft.attendance.data.Status.EXCUSED -> 0x331565C0
        com.hayalnaft.attendance.data.Status.ESCAPED -> 0x337B1FA2
        else -> null
    }

    fun eventLabel(type: Int, points: Int) = when (type) {
        EventType.POINTS -> "نشاط \u200E+$points"
        EventType.GOOD -> "سلوك جيد"
        EventType.BAD -> "سلوك مشاغب"
        else -> "ملاحظة"
    }

    /** Short report sent as a WhatsApp or SMS message. */
    fun studentText(db: Db, school: School, cls: SchoolClass, student: Student, range: DateRange = DateRange.ALL): String {
        val st = db.studentStats(student.id, range)
        val t = db.eventTotals(student.id, range)
        val subjects = db.subjects(school.id)
        val grades = db.studentGrades(student.id)
        return buildString {
            appendLine("تقرير الطالب: ${student.name}")
            appendLine("${cls.title} — ${school.name}")
            appendLine("التاريخ: ${Dates.display(Dates.today())}")
            if (range != DateRange.ALL) appendLine("الفترة: ${Periods.describe(range)}")
            appendLine()
            st?.attendanceRate?.let { appendLine("نسبة الحضور: $it%") }
            appendLine("الحضور: ${st?.present ?: 0} | الغياب: ${st?.absent ?: 0} | التأخر: ${st?.late ?: 0} | الإجازات: ${st?.excused ?: 0} | الهروب: ${st?.escaped ?: 0}")
            appendLine("نقاط النشاط: ${t.points} | سلوك جيد: ${t.good} | سلوك مشاغب: ${t.bad}")
            val lines = subjects.mapNotNull { sub ->
                val r = result(grades[sub.id], student.id, school, cls)
                val g = bestGrade(r) ?: r.semester1 ?: return@mapNotNull null
                "• ${sub.name}: $g${if (r.status.isNotBlank()) " (${r.status})" else ""}"
            }
            if (lines.isNotEmpty()) {
                appendLine()
                appendLine("الدرجات:")
                lines.forEach { appendLine(it) }
            }
            db.events(student.id).firstOrNull { it.note.isNotBlank() }?.let {
                appendLine()
                appendLine("آخر ملاحظة: ${it.note}")
            }
            appendLine()
            append("إدارة ${school.name}")
        }
    }

    /** Certificate of appreciation for a student exempted in one or more subjects. */
    fun certificate(context: Context, school: School, cls: SchoolClass, student: Student, subjects: List<Pair<String, Int>>): File {
        val pdf = PdfBuilder(landscape = true, pageNumbers = false)
        val c = pdf.canvas
        val w = pdf.pageWidth.toFloat()
        val h = pdf.pageHeight.toFloat()
        c.drawRect(RectF(14f, 14f, w - 14, h - 14), Paint().apply { color = PdfBuilder.NAVY; style = Paint.Style.STROKE; strokeWidth = 6f })
        c.drawRect(RectF(24f, 24f, w - 24, h - 24), Paint().apply { color = PdfBuilder.GOLD; style = Paint.Style.STROKE; strokeWidth = 2f })
        pdf.space(14f)
        pdf.header(context, school, "")
        pdf.space(40f)
        pdf.text("شهادة تقديرية", 34f, true, PdfBuilder.NAVY, Layout.Alignment.ALIGN_CENTER, 18f)
        val subjectText = subjects.joinToString("، ") { "${it.first} (${it.second})" }
        val body = "تتقدم إدارة ${school.name} بخالص الشكر والتقدير إلى الطالب\n${student.name}\n" +
            "في ${cls.title}، لتفوقه وحصوله على الإعفاء في ${if (subjects.size > 1) "المواد" else "مادة"}: $subjectText\n" +
            "للعام الدراسي ${school.yearText}، متمنين له دوام التألق والنجاح."
        pdf.text(body, 18f, false, android.graphics.Color.BLACK, Layout.Alignment.ALIGN_CENTER, 20f)
        pdf.space(40f)
        pdf.signatures(if (school.teacher.isBlank()) "المدرس" else "المدرس\n${school.teacher}", if (school.principal.isBlank()) "مدير المدرسة" else "مدير المدرسة\n${school.principal}")
        return pdf.save(PdfFiles.file(context, "شهادة تقديرية ${student.name}"))
    }

    fun lessonPlan(context: Context, school: School, plan: LessonPlan): File {
        val pdf = PdfBuilder()
        pdf.header(context, school, "الخطة التربوية اليومية")
        pdf.table(
            listOf("اليوم والتاريخ", "الصف والشعبة", "المادة", "عنوان الموضوع"),
            listOf(listOf(Dates.pretty(plan.date), plan.classTitle, plan.subjectName, plan.title)),
            listOf(1.4f, 1.3f, 1.1f, 2.2f),
        )
        val sections = listOf(
            "الأهداف المعرفية" to plan.cognitive,
            "الأهداف الوجدانية" to plan.affective,
            "الأهداف المهارية (النفسحركية)" to plan.psychomotor,
            "الوسائل التعليمية" to plan.aids,
            "خطوات سير الدرس" to plan.steps,
            "الواجب البيتي" to plan.homework,
            "ملاحظات" to plan.notes,
        )
        for ((title, body) in sections) {
            if (body.isBlank()) continue
            pdf.heading(title)
            pdf.text(body, 11f)
        }
        pdf.signatures(if (school.teacher.isBlank()) "المدرس" else "المدرس: ${school.teacher}", "المشرف / مدير المدرسة")
        return pdf.save(PdfFiles.file(context, "خطة ${plan.title} ${plan.date}"))
    }

    private fun roomText(cls: SchoolClass) = if (cls.room.isBlank()) "" else " — قاعة ${cls.room}"

    private fun statusColor(status: String): Int? = when (status) {
        "ناجح" -> 0x332E7D32
        "معفى" -> 0x55F2A900
        "مكمل" -> 0x33C62828
        else -> null
    }
}
