@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package com.hayalnaft.attendance.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Calculate
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.DoneAll
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.FilterChip
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.EditNote
import androidx.compose.material3.AssistChip
import com.hayalnaft.attendance.data.CalcExtra
import com.hayalnaft.attendance.data.CalcExtraMark
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Surface
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hayalnaft.attendance.AppState
import com.hayalnaft.attendance.data.CalcMode
import com.hayalnaft.attendance.data.GradeRole
import com.hayalnaft.attendance.data.MonthCalcSettings
import com.hayalnaft.attendance.data.School
import com.hayalnaft.attendance.data.SchoolClass
import com.hayalnaft.attendance.data.Student
import com.hayalnaft.attendance.data.Subject
import com.hayalnaft.attendance.util.Dates
import com.hayalnaft.attendance.util.NameSearch
import com.hayalnaft.attendance.util.ReportDoc
import com.hayalnaft.attendance.util.Reports

private fun fmt(d: Double) = if (d == Math.floor(d)) d.toLong().toString() else d.toString()

/**
 * Grade calculator of a month: the teacher picks a monthly column of the class and subject; each student's daily grade
 * comes from the attendance and daily tests of the month (full marks when only attendance was taken), can be changed
 * by hand, and joins the exam mark to give the month's grade, which can then be written into the grade book.
 */
@Composable
fun MonthCalcPanel(
    app: AppState,
    school: School,
    cls: SchoolClass,
    subject: Subject,
    students: List<Student>,
    onExport: (String, () -> ReportDoc) -> Unit,
) {
    val v = app.version
    val columns = remember(v, cls.id, subject.id) {
        app.db.gradeColumns(cls.id, subject.id).filter { it.role == GradeRole.S1 || it.role == GradeRole.S2 }
    }
    var selected by rememberSaveable(cls.id, subject.id) { mutableStateOf<Long?>(null) }
    val column = columns.firstOrNull { it.id == selected } ?: columns.firstOrNull()
    var search by rememberSaveable { mutableStateOf("") }
    var editSettings by remember { mutableStateOf(false) }
    var confirmApply by remember { mutableStateOf(false) }
    var editingExtra by remember { mutableStateOf<CalcExtra?>(null) }
    var noteFor by remember { mutableStateOf<Triple<Student, CalcExtra, CalcExtraMark?>?>(null) }

    if (column == null) {
        EmptyState(
            Icons.Filled.Calculate,
            "لا توجد أشهر لحسابها",
            "أضف الأشهر (الشهر الأول، الشهر الثاني…) من تبويب «الدرجات الشهرية» ثم ارجع هنا لحساب درجتها مع اليومي",
        )
        return
    }
    val settings = remember(v, column.id) { app.db.monthCalc(column, Dates.monthStart(), Dates.today()) }
    val rows = remember(v, column.id, students) { Reports.monthCalcRows(app.db, students, cls, subject, column, settings) }
    val book = remember(v, column.id) { app.db.subjectGrades(cls.id, subject.id).marks[column.id] ?: emptyMap() }
    val ready = rows.count { it.result.final != null }
    val scaled = settings.inputMax != settings.dailyMax
    val examScaled = settings.examIn != settings.examMax
    val extras = remember(v, column.id) { app.db.calcExtras(column.id) }

    val shown = rows.withIndex().filter { NameSearch.matches(it.value.student.name, search) }
    // One list for everything, so the settings, buttons and search scroll away with the students.
    val listState = rememberLazyListState()
    var showSearchBar by remember { mutableStateOf(false) }
    LaunchedEffect(listState) {
        var lastIndex = 0
        var lastOffset = 0
        snapshotFlow { listState.firstVisibleItemIndex to listState.firstVisibleItemScrollOffset }.collect { (i, o) ->
            val up = i < lastIndex || (i == lastIndex && o < lastOffset)
            val down = i > lastIndex || (i == lastIndex && o > lastOffset)
            if (up) showSearchBar = true else if (down) showSearchBar = false
            lastIndex = i
            lastOffset = o
        }
    }
    Box {
    LazyColumn(
        state = listState,
        modifier = Modifier.testTag("calc-list"),
        contentPadding = PaddingValues(bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
      item(key = "header") {
       Column {
        OptionChips(columns.map { it.id }, column.id, { id ->
            columns.first { it.id == id }.let { "${it.title} (${fmt(it.maxMark)})" }
        }, Modifier.padding(vertical = 4.dp)) { selected = it }

        Card(
            colors = CardDefaults.cardColors(containerColor = Ink.copy(alpha = 0.07f)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 4.dp),
        ) {
            Row(Modifier.fillMaxWidth().padding(start = 12.dp, top = 8.dp, bottom = 8.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("${column.title} من ${fmt(column.maxMark)}", fontWeight = FontWeight.Bold)
                    Text(
                        "من ${Dates.display(settings.from)} إلى ${Dates.display(settings.to)}\n" +
                            "${CalcMode.label(settings.mode)}\n" +
                            "الامتحان " + (if (examScaled) "يُكتب من ${fmt(settings.examIn)} ويتحول إلى " else "من ") + fmt(settings.examMax) +
                            " • اليومي " + (if (scaled) "يُكتب من ${fmt(settings.inputMax)} ويتحول إلى " else "من ") + fmt(settings.dailyMax) + "\n" +
                            "خصم: غياب ${fmt(settings.absentDeduction)} • تأخر ${fmt(settings.lateDeduction)} • هروب ${fmt(settings.escapedDeduction)}",
                        style = MaterialTheme.typography.labelSmall,
                        color = Muted,
                    )
                }
                IconButton(onClick = { editSettings = true }) { Icon(Icons.Filled.Settings, "إعدادات الحساب", tint = Ink) }
                IconButton(onClick = {
                    onExport("${column.title} مع اليومي — ${subject.name}") { Reports.monthCalcDoc(app.db, school, cls, subject, column) }
                }) { Icon(Icons.Filled.Share, "إرسال الكشف", tint = PresentGreen) }
            }
        }

        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier.padding(horizontal = 12.dp),
        ) {
            extras.forEach { e ->
                AssistChip(onClick = { editingExtra = e }, label = { Text("${e.title} (${fmt(e.maxMark)})") },
                    leadingIcon = { Icon(Icons.Filled.Edit, null, modifier = Modifier.size(16.dp)) })
            }
            AssistChip(onClick = { editingExtra = CalcExtra(0, column.id, "", 5.0) }, label = { Text("إضافة خانة درجات") },
                leadingIcon = { Icon(Icons.Filled.Add, null, modifier = Modifier.size(16.dp)) })
        }

        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                "اكتب درجة الامتحان لكل طالب، واليومي يُحسب تلقائياً ويمكن تعديله",
                style = MaterialTheme.typography.labelSmall,
                color = Muted,
                modifier = Modifier.weight(1f),
            )
            Button(onClick = { confirmApply = true }, enabled = ready > 0) {
                Icon(Icons.Filled.DoneAll, null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(4.dp))
                Text("اعتماد ($ready)")
            }
        }

        SearchField(search, { search = it }, Modifier.padding(horizontal = 12.dp, vertical = 4.dp))
        if (shown.isEmpty()) NoSearchResults(search)
       }
      }
            items(shown, key = { it.value.student.id }) { (i, r) ->
                val final = r.result.final
                val inBook = book[r.student.id]
                Card(
                    colors = CardDefaults.cardColors(containerColor = CardBg),
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier.padding(horizontal = 12.dp),
                ) {
                    Column(Modifier.padding(10.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("${i + 1}.", color = Muted, modifier = Modifier.width(28.dp))
                            Text(r.student.name, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Spacer(Modifier.width(4.dp))
                            if (final != null) {
                                Tag("الدرجة: $final", if (final >= column.maxMark / 2) PresentGreen else AbsentRed)
                            }
                        }
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.padding(top = 4.dp)) {
                            if (r.days.absent > 0) Tag("غياب ${r.days.absent}", AbsentRed)
                            if (r.days.escaped > 0) Tag("هروب ${r.days.escaped}", EscapedPurple)
                            if (r.days.late > 0) Tag("تأخر ${r.days.late}", LateOrange)
                            if (r.days.excused > 0) Tag("مجاز ${r.days.excused}", ExcusedBlue)
                            if (r.testAverage != null) Tag("اختبارات يومية ${r.tests}: ${r.testAverage}", Ink)
                            if (inBook != null && final != null && inBook != final.toDouble()) Tag("في الدفتر ${fmt(inBook)}", Muted)
                            r.mark?.exam?.takeIf { it > settings.examIn }?.let {
                                Tag("الامتحان ${fmt(it)} أكبر من ${fmt(settings.examIn)}: راجع الإعدادات", AbsentRed)
                            }
                            if (examScaled) r.result.exam?.let { Tag("الامتحان ${fmt(Math.round(it * 10) / 10.0)}/${fmt(settings.examMax)}", ExcusedBlue) }
                            if (scaled) Tag("اليومي ${r.result.daily}/${fmt(settings.dailyMax)}", ExcusedBlue)
                            if (r.result.extras != 0.0) Tag("مضاف ${fmt(r.result.extras)}", Gold)
                        }
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.padding(top = 6.dp),
                        ) {
                            GradeInput(r.mark?.exam, settings.examIn, Modifier.weight(1f), "الامتحان /${fmt(settings.examIn)}") {
                                app.db.setCalcExam(column.id, r.student.id, it)
                                app.changed()
                            }
                            // Clearing the box does not save; the reset button brings back the calculated grade.
                            GradeInput(r.result.dailyInput, settings.inputMax, Modifier.weight(1f), (if (r.result.edited) "اليومي (معدّل)" else "اليومي") + " /${fmt(settings.inputMax)}") {
                                if (it != null) {
                                    app.db.setCalcDaily(column.id, r.student.id, if (it == r.result.autoDaily.toDouble()) null else it)
                                    app.changed()
                                }
                            }
                            if (r.result.edited) {
                                IconButton(onClick = {
                                    app.db.setCalcDaily(column.id, r.student.id, null)
                                    app.changed()
                                }) { Icon(Icons.Filled.Replay, "رجوع لليومي المحسوب (${r.result.autoDaily})", tint = LateOrange) }
                            }
                        }
                        extras.forEach { e ->
                            val m = r.extras[e.id]
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier.padding(top = 6.dp),
                            ) {
                                GradeInput(m?.value, e.maxMark, Modifier.weight(1f), "${e.title} /${fmt(e.maxMark)}") {
                                    app.db.setCalcExtraMark(e.id, r.student.id, it, m?.note.orEmpty())
                                    app.changed()
                                }
                                TextButton(onClick = { noteFor = Triple(r.student, e, m) }) {
                                    Icon(Icons.Filled.EditNote, null, modifier = Modifier.size(18.dp), tint = if (m?.note.isNullOrBlank()) Muted else Ink)
                                    Spacer(Modifier.width(2.dp))
                                    Text(if (m?.note.isNullOrBlank()) "السبب" else "تعديل السبب", color = if (m?.note.isNullOrBlank()) Muted else Ink)
                                }
                            }
                            if (!m?.note.isNullOrBlank()) {
                                Text("السبب: ${m!!.note}", style = MaterialTheme.typography.labelSmall, color = Muted, modifier = Modifier.padding(start = 4.dp))
                            }
                        }
                    }
                }
            }
    }
    // A search bar that drops in on a small scroll up once the page's own search has scrolled away.
    AnimatedVisibility(
        visible = showSearchBar && listState.firstVisibleItemIndex > 0,
        enter = slideInVertically { -it } + fadeIn(),
        exit = slideOutVertically { -it } + fadeOut(),
    ) {
        Surface(color = MaterialTheme.colorScheme.background, shadowElevation = 4.dp, modifier = Modifier.fillMaxWidth()) {
            SearchField(search, { search = it }, Modifier.padding(horizontal = 12.dp, vertical = 6.dp))
        }
    }
    }

    editingExtra?.let { e ->
        ExtraDialog(
            e,
            onDismiss = { editingExtra = null },
            onSave = {
                app.db.saveCalcExtra(it)
                app.changed()
            },
            onDelete = {
                editingExtra = null
                app.guard {
                    app.db.deleteCalcExtra(e.id)
                    app.changed()
                }
            },
        )
    }
    noteFor?.let { (st, e, m) ->
        var note by remember { mutableStateOf(m?.note.orEmpty()) }
        AlertDialog(
            onDismissRequest = { noteFor = null },
            title = { Text("سبب ${e.title}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(st.name, fontWeight = FontWeight.Bold)
                    OutlinedTextField(
                        value = note, onValueChange = { note = it }, minLines = 2,
                        placeholder = { Text("مثلاً: نشاط صفي، تقرير، مشاركة بمسابقة…") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            },
            confirmButton = {
                Button(onClick = {
                    app.db.setCalcExtraMark(e.id, st.id, m?.value, note.trim())
                    app.changed()
                    noteFor = null
                }) { Text("حفظ") }
            },
            dismissButton = { TextButton(onClick = { noteFor = null }) { Text("إلغاء") } },
        )
    }
    if (editSettings) {
        CalcSettingsDialog(settings, column.maxMark, onDismiss = { editSettings = false }) {
            app.db.saveMonthCalc(it)
            app.changed()
        }
    }
    if (confirmApply) {
        AlertDialog(
            onDismissRequest = { confirmApply = false },
            icon = { Icon(Icons.Filled.DoneAll, null, tint = PresentGreen) },
            title = { Text("اعتماد درجات ${column.title}") },
            text = {
                Text(
                    "ستُكتب الدرجة النهائية (الامتحان مع اليومي والدرجات المضافة) لـ $ready طالب في عمود «${column.title}» بدفتر الدرجات، " +
                        "وتدخل بحساب الفصل والسعي السنوي. درجة الامتحان الأصلية تبقى محفوظة بالحاسبة. " +
                        "الطلاب الذين لم تُكتب درجة امتحانهم لا تتغير درجتهم.",
                )
            },
            confirmButton = {
                Button(onClick = {
                    rows.forEach { r -> r.result.final?.let { app.db.setColumnMark(column.id, r.student.id, it.toDouble()) } }
                    app.changed()
                    app.toast("تم اعتماد درجات ${column.title} لـ $ready طالب")
                    confirmApply = false
                }) { Text("اعتماد") }
            },
            dismissButton = { TextButton(onClick = { confirmApply = false }) { Text("إلغاء") } },
        )
    }
}

@Composable
internal fun CalcSettingsDialog(initial: MonthCalcSettings, columnMax: Double, onDismiss: () -> Unit, onSave: (MonthCalcSettings) -> Unit) {
    var from by remember { mutableStateOf(initial.from) }
    var to by remember { mutableStateOf(initial.to) }
    var mode by remember { mutableStateOf(initial.mode) }
    var examMax by remember { mutableStateOf(fmt(initial.examMax)) }
    var examIn by remember { mutableStateOf(fmt(initial.examIn)) }
    var dailyMax by remember { mutableStateOf(fmt(initial.dailyMax)) }
    var inputMax by remember { mutableStateOf(fmt(initial.inputMax)) }
    var deductionsEdited by remember { mutableStateOf(false) }
    var absent by remember { mutableStateOf(fmt(initial.absentDeduction)) }
    var late by remember { mutableStateOf(fmt(initial.lateDeduction)) }
    var escaped by remember { mutableStateOf(fmt(initial.escapedDeduction)) }
    var picking by remember { mutableStateOf<Int?>(null) }
    val examV = examMax.toDoubleOrNull()?.takeIf { it > 0 }
    val dailyV = dailyMax.toDoubleOrNull()?.takeIf { it > 0 }
    val inputV = inputMax.toDoubleOrNull()?.takeIf { it > 0 }
    val examInV = examIn.toDoubleOrNull()?.takeIf { it > 0 }
    val absentV = absent.toDoubleOrNull()
    val lateV = late.toDoubleOrNull()
    val escapedV = escaped.toDoubleOrNull()
    val valid = examV != null && examInV != null && dailyV != null && inputV != null && absentV != null && lateV != null && escapedV != null && from <= to

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("إعدادات حساب الشهر") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("أيام الشهر (للحضور والاختبارات اليومية)", style = MaterialTheme.typography.labelLarge)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { picking = 0 }, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Filled.CalendarMonth, null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("من ${Dates.short(from)}")
                    }
                    OutlinedButton(onClick = { picking = 1 }, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Filled.CalendarMonth, null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("إلى ${Dates.short(to)}")
                    }
                }
                if (from > to) Text("تاريخ البداية بعد النهاية", color = AbsentRed, style = MaterialTheme.typography.labelSmall)
                Text("طريقة الحساب", style = MaterialTheme.typography.labelLarge)
                listOf(CalcMode.AVERAGE, CalcMode.SUM).forEach { m ->
                    FilterChip(selected = mode == m, onClick = { mode = m }, label = { Text(CalcMode.label(m)) }, colors = chipColors())
                }
                Text(
                    if (mode == CalcMode.SUM) "الدرجة = الامتحان + اليومي (مثلاً امتحان من 80 ويومي من 20 لشهر من 100)"
                    else "الدرجة = (الامتحان + اليومي) ÷ 2، كل واحد يُحوَّل لدرجة الشهر العظمى",
                    style = MaterialTheme.typography.bodySmall,
                    color = Muted,
                )
                NumberField(examIn, "أكتب الامتحان من") { examIn = it }
                NumberField(examMax, "ويتحول الامتحان إلى") { examMax = it }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("50", "70", "75", "80", "100").forEach { m ->
                        FilterChip(selected = examMax == m, onClick = { examMax = m }, label = { Text("إلى $m") }, colors = chipColors())
                    }
                }
                NumberField(inputMax, "أكتب اليومي من") { inputMax = it }
                NumberField(dailyMax, "ويتحول اليومي إلى") { dailyMax = it }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("10", "20", "25", "50", "100").forEach { m ->
                        FilterChip(selected = dailyMax == m, onClick = { dailyMax = m }, label = { Text("إلى $m") }, colors = chipColors())
                    }
                }
                Text(
                    "مثلاً تكتب الامتحان من 100 ويتحول إلى 75، واليومي يتحول إلى 25: الطالب اللي ياخذ 80 بالامتحان يصير 60 ويُضاف له اليومي.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Muted,
                )
                if (mode == CalcMode.SUM && examV != null && dailyV != null) {
                    val total = examV + dailyV
                    Text(
                        "المجموع: ${fmt(examV)} + ${fmt(dailyV)} = ${fmt(total)} من ${fmt(columnMax)}",
                        color = if (total == columnMax) PresentGreen else LateOrange,
                        fontWeight = FontWeight.Bold,
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                Text("الخصم من اليومي (من ${inputMax.ifBlank { "-" }}) عن كل يوم", style = MaterialTheme.typography.labelLarge)
                NumberField(absent, "غياب") { absent = it; deductionsEdited = true }
                NumberField(late, "تأخر") { late = it; deductionsEdited = true }
                NumberField(escaped, "هروب") { escaped = it; deductionsEdited = true }
                Text(
                    "اليومي = معدل الاختبارات اليومية بالشهر، وإذا ماكو اختبارات وبس حضور ياخذ الدرجة كاملة، وبعدها يُطرح خصم الغياب والتأخر والهروب. الإجازة بدون خصم.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Muted,
                )
            }
        },
        confirmButton = {
            Button(enabled = valid, onClick = {
                // Deductions are marks of the input scale: when only the scale changed, keep them in proportion.
                val k = if (!deductionsEdited && inputV!! != initial.inputMax) inputV / initial.inputMax else 1.0
                fun keep(x: Double) = Math.round(x * k * 10) / 10.0
                onSave(initial.copy(from = from, to = to, mode = mode, examMax = examV!!, dailyMax = dailyV!!,
                    examInputMax = examInV!!,
                    dailyInputMax = inputV!!,
                    absentDeduction = keep(absentV!!), lateDeduction = keep(lateV!!), escapedDeduction = keep(escapedV!!)))
                onDismiss()
            }) { Text("حفظ") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("إلغاء") } },
    )

    picking?.let { which ->
        val state = rememberDatePickerState(initialSelectedDateMillis = Dates.toUtcMillis(if (which == 0) from else to))
        DatePickerDialog(
            onDismissRequest = { picking = null },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { ms -> Dates.fromUtcMillis(ms).let { if (which == 0) from = it else to = it } }
                    picking = null
                }) { Text("تم") }
            },
            dismissButton = { TextButton(onClick = { picking = null }) { Text("إلغاء") } },
        ) { DatePicker(state) }
    }
}

@Composable
private fun NumberField(value: String, label: String, onChange: (String) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(label, modifier = Modifier.weight(1f))
        OutlinedTextField(
            value = value, onValueChange = { t -> onChange(t.filter { it.isDigit() || it == '.' }.take(5)) },
            singleLine = true, isError = value.toDoubleOrNull() == null,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.width(96.dp),
        )
    }
}

/** Add, rename or remove an extra grade of the month. */
@Composable
private fun ExtraDialog(initial: CalcExtra, onDismiss: () -> Unit, onSave: (CalcExtra) -> Unit, onDelete: () -> Unit) {
    var title by remember { mutableStateOf(initial.title) }
    var max by remember { mutableStateOf(fmt(initial.maxMark)) }
    val maxV = max.toDoubleOrNull()?.takeIf { it > 0 }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (initial.id == 0L) "إضافة خانة درجات" else "تعديل ${initial.title}") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = title, onValueChange = { title = it }, singleLine = true,
                    label = { Text("اسم الخانة") }, placeholder = { Text("مثلاً: نشاط، تقرير، مكافأة") },
                    modifier = Modifier.fillMaxWidth(),
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("نشاط", "تقرير", "مشاركة", "مكافأة").forEach { t ->
                        FilterChip(selected = title == t, onClick = { title = t }, label = { Text(t) }, colors = chipColors())
                    }
                }
                NumberField(max, "الدرجة العظمى") { max = it }
                Text(
                    "درجة الخانة تُضاف إلى درجة الشهر (بدون أن تتجاوز الدرجة العظمى للشهر)، ويمكن كتابة سبب لكل طالب.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Muted,
                )
                if (initial.id != 0L) {
                    TextButton(onClick = onDelete) {
                        Icon(Icons.Filled.Delete, null, tint = AbsentRed)
                        Spacer(Modifier.width(4.dp))
                        Text("حذف الخانة ودرجاتها", color = AbsentRed)
                    }
                }
            }
        },
        confirmButton = {
            Button(enabled = title.isNotBlank() && maxV != null, onClick = {
                onSave(initial.copy(title = title.trim(), maxMark = maxV!!))
                onDismiss()
            }) { Text("حفظ") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("إلغاء") } },
    )
}
