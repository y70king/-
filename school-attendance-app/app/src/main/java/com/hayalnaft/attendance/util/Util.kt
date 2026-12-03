package com.hayalnaft.attendance.util

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.telephony.SmsManager
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import com.hayalnaft.attendance.data.DateRange
import com.hayalnaft.attendance.data.Student
import com.hayalnaft.attendance.data.defaultYear
import java.util.Calendar
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

class Prefs(context: Context) {
    private val sp = context.getSharedPreferences("settings", Context.MODE_PRIVATE)

    var schoolId: Long
        get() = sp.getLong("school", 0)
        set(v) = sp.edit().putLong("school", v).apply()

    var autoSend: Boolean
        get() = sp.getBoolean("auto_send", true)
        set(v) = sp.edit().putBoolean("auto_send", v).apply()

    var notifyLate: Boolean
        get() = sp.getBoolean("notify_late", false)
        set(v) = sp.edit().putBoolean("notify_late", v).apply()

    var absentTemplate: String
        get() = sp.getString("absent_tpl", null) ?: DEFAULT_ABSENT
        set(v) = sp.edit().putString("absent_tpl", v).apply()

    var lateTemplate: String
        get() = sp.getString("late_tpl", null) ?: DEFAULT_LATE
        set(v) = sp.edit().putString("late_tpl", v).apply()

    var escapedTemplate: String
        get() = sp.getString("escaped_tpl", null) ?: DEFAULT_ESCAPED
        set(v) = sp.edit().putString("escaped_tpl", v).apply()

    var countryCode: String
        get() = sp.getString("country_code", null) ?: "964"
        set(v) = sp.edit().putString("country_code", v).apply()

    /** How parents are notified: [CHANNEL_SMS] sends from the SIM, [CHANNEL_WHATSAPP] opens WhatsApp. */
    var channel: String
        get() = sp.getString("channel", null) ?: CHANNEL_WHATSAPP
        set(v) = sp.edit().putString("channel", v).apply()

    /** PIN asked before deleting data; empty means no protection. */
    var pin: String
        get() = sp.getString("pin", null) ?: ""
        set(v) = sp.edit().putString("pin", v).apply()

    var alarmsEnabled: Boolean
        get() = sp.getBoolean("alarms", true)
        set(v) = sp.edit().putBoolean("alarms", v).apply()

    /** Minutes before a lesson that its alarm rings. */
    var alarmLead: Int
        get() = sp.getInt("alarm_lead", 5)
        set(v) = sp.edit().putInt("alarm_lead", v).apply()

    /** Ask for the PIN when opening the app (and after it was in the background for a while). */
    var lockApp: Boolean
        get() = sp.getBoolean("lock_app", false)
        set(v) = sp.edit().putBoolean("lock_app", v).apply()

    /** "system", "light" or "dark". */
    var theme: String
        get() = sp.getString("theme", null) ?: "system"
        set(v) = sp.edit().putString("theme", v).apply()

    /** Absence days after which the parent gets a warning; 0 turns it off. */
    var absenceLimit: Int
        get() = sp.getInt("absence_limit", 0)
        set(v) = sp.edit().putInt("absence_limit", v).apply()

    var limitTemplate: String
        get() = sp.getString("limit_tpl", null) ?: DEFAULT_LIMIT
        set(v) = sp.edit().putString("limit_tpl", v).apply()

    /** Students already warned for the current absence limit, so the warning goes out once. */
    fun limitWarned(studentId: Long): Boolean = sp.getStringSet("limit_warned_$absenceLimit", emptySet())!!.contains("$studentId")

    fun markLimitWarned(studentId: Long) {
        val key = "limit_warned_$absenceLimit"
        sp.edit().putStringSet(key, sp.getStringSet(key, emptySet())!! + "$studentId").apply()
    }

    companion object {
        const val DEFAULT_LIMIT =
            "ولي أمر الطالب {الطالب} المحترم، نود إعلامكم بأن عدد أيام غياب ابنكم بلغ {العدد} يوماً. يرجى مراجعة إدارة {المدرسة}."
        const val CHANNEL_SMS = "sms"
        const val CHANNEL_WHATSAPP = "whatsapp"
        const val DEFAULT_ABSENT =
            "ولي أمر الطالب {الطالب} المحترم، نعلمكم بغياب ابنكم عن الدوام يوم {اليوم} {التاريخ}. إدارة {المدرسة}"
        const val DEFAULT_ESCAPED =
            "ولي أمر الطالب {الطالب} المحترم، نعلمكم بهروب ابنكم من الدوام يوم {اليوم} {التاريخ} دون إذن. يرجى مراجعة إدارة {المدرسة}."
        const val DEFAULT_LATE =
            "ولي أمر الطالب {الطالب} المحترم، نعلمكم بتأخر ابنكم عن الدوام يوم {اليوم} {التاريخ}. إدارة {المدرسة}"
    }
}

object Dates {
    private fun iso() = SimpleDateFormat("yyyy-MM-dd", Locale.US)
    private fun isoUtc() = iso().apply { timeZone = TimeZone.getTimeZone("UTC") }

    fun today(): String = iso().format(Date())
    fun monthStart(): String = SimpleDateFormat("yyyy-MM-01", Locale.US).format(Date())
    private fun parse(s: String): Date = runCatching { iso().parse(s) }.getOrNull() ?: Date()
    fun dayName(s: String): String = SimpleDateFormat("EEEE", Locale("ar")).format(parse(s))
    fun display(s: String): String = SimpleDateFormat("yyyy/MM/dd", Locale.US).format(parse(s))
    /** Day and month, e.g. 20/10. */
    fun short(s: String): String = SimpleDateFormat("dd/MM", Locale.US).format(parse(s))
    fun pretty(s: String): String = "${dayName(s)} ${display(s)}"
    fun clock(minutes: Int): String {
        val h = minutes / 60
        val m = minutes % 60
        val h12 = if (h % 12 == 0) 12 else h % 12
        return String.format(Locale.US, "%d:%02d %s", h12, m, if (h < 12) "ص" else "م")
    }
    fun time(ms: Long): String = SimpleDateFormat("yyyy/MM/dd  hh:mm a", Locale.US).format(Date(ms))
    fun toUtcMillis(s: String): Long = runCatching { isoUtc().parse(s)?.time }.getOrNull() ?: System.currentTimeMillis()
    fun fromUtcMillis(ms: Long): String = isoUtc().format(Date(ms))
}

/** Report periods following the Iraqi school calendar (year from September, second semester from February). */
object Periods {
    private fun iso(c: Calendar) = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(c.time)
    private fun date(y: Int, m: Int, d: Int) = String.format(Locale.US, "%04d-%02d-%02d", y, m, d)

    fun options(schoolYear: String, now: Calendar = Calendar.getInstance()): List<DateRange> {
        val today = iso(now)
        val startYear = Regex("""\d{4}""").find(schoolYear)?.value?.toInt()
            ?: Regex("""\d{4}""").find(defaultYear())!!.value.toInt()
        val week = (now.clone() as Calendar).apply {
            add(Calendar.DAY_OF_YEAR, -((get(Calendar.DAY_OF_WEEK) - Calendar.SATURDAY + 7) % 7))
        }
        val monthStart = (now.clone() as Calendar).apply { set(Calendar.DAY_OF_MONTH, 1) }
        val monthEnd = (monthStart.clone() as Calendar).apply { set(Calendar.DAY_OF_MONTH, getActualMaximum(Calendar.DAY_OF_MONTH)) }
        val lastStart = (monthStart.clone() as Calendar).apply { add(Calendar.MONTH, -1) }
        val lastEnd = (lastStart.clone() as Calendar).apply { set(Calendar.DAY_OF_MONTH, getActualMaximum(Calendar.DAY_OF_MONTH)) }
        return listOf(
            DateRange(today, today, "اليوم"),
            DateRange(iso(week), today, "هذا الأسبوع"),
            DateRange(iso(monthStart), iso(monthEnd), "هذا الشهر"),
            DateRange(iso(lastStart), iso(lastEnd), "الشهر الماضي"),
            DateRange(date(startYear, 9, 1), date(startYear + 1, 1, 31), "الفصل الأول"),
            DateRange(date(startYear + 1, 2, 1), date(startYear + 1, 6, 30), "الفصل الثاني"),
            DateRange(date(startYear, 9, 1), date(startYear + 1, 8, 31), "السنة الدراسية"),
            DateRange.ALL,
        )
    }

    fun describe(r: DateRange): String = when {
        r == DateRange.ALL -> r.label
        r.from == r.to -> "${r.label} (${Dates.display(r.from)})"
        else -> "${r.label}: من ${Dates.display(r.from)} إلى ${Dates.display(r.to)}"
    }
}

/** Name search that ignores the usual Arabic spelling differences (hamza forms, ta marbuta, alef maqsura, harakat). */
object NameSearch {
    private val marks = Regex("[\u064B-\u065F\u0670\u0640]")

    fun normalize(s: String): String = s.replace(marks, "")
        .replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ٱ', 'ا')
        .replace('ة', 'ه').replace('ى', 'ي').replace('ؤ', 'و').replace('ئ', 'ي')
        .replace(Regex("\\s+"), " ").trim().lowercase()

    /** True when every word of the query appears in the name (in any order), or the query matches the phone. */
    fun matches(name: String, query: String, phone: String = ""): Boolean {
        if (query.isBlank()) return true
        val n = normalize(name)
        val words = normalize(query).split(' ').filter { it.isNotEmpty() }
        if (words.all { n.contains(it) }) return true
        val digits = query.filter { it.isDigit() }
        return digits.length >= 3 && phone.contains(digits)
    }
}

object Templates {
    fun fill(template: String, student: Student?, school: String, date: String, subject: String = ""): String =
        template
            .replace("{المادة}", subject)
            .replace("{الطالب}", student?.name ?: "")
            .replace("{الصف}", student?.className ?: "")
            .replace("{المدرسة}", school)
            .replace("{اليوم}", Dates.dayName(date))
            .replace("{التاريخ}", Dates.display(date))
}

object Phone {
    fun hasSmsPermission(context: Context): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED

    /** Sends an SMS straight from the phone's SIM. Works without internet. */
    fun sendSms(context: Context, phone: String, body: String): Boolean = try {
        val sm: SmsManager = if (Build.VERSION.SDK_INT >= 31) {
            context.getSystemService(SmsManager::class.java)
        } else {
            @Suppress("DEPRECATION")
            SmsManager.getDefault()
        }
        val parts = sm.divideMessage(body)
        if (parts.size > 1) sm.sendMultipartTextMessage(phone, null, parts, null, null)
        else sm.sendTextMessage(phone, null, body, null, null)
        true
    } catch (e: Exception) {
        false
    }

    fun dial(context: Context, phone: String) =
        start(context, Intent(Intent.ACTION_DIAL, Uri.parse("tel:$phone")))

    fun openSmsApp(context: Context, phone: String, body: String) =
        start(context, Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$phone")).putExtra("sms_body", body))

    fun waNumber(phone: String, countryCode: String): String {
        val d = phone.filter { it.isDigit() }
        return when {
            d.startsWith("00") -> d.drop(2)
            d.startsWith("0") -> countryCode + d.drop(1)
            else -> d
        }
    }

    /** Opens the parent's WhatsApp chat with the message ready to send (WhatsApp, then WhatsApp Business, then the browser). */
    fun whatsapp(context: Context, phone: String, body: String, countryCode: String) {
        val uri = Uri.parse("https://api.whatsapp.com/send?phone=${waNumber(phone, countryCode)}&text=" + Uri.encode(body))
        for (pkg in listOf("com.whatsapp", "com.whatsapp.w4b")) {
            try {
                context.startActivity(Intent(Intent.ACTION_VIEW, uri).setPackage(pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                return
            } catch (e: ActivityNotFoundException) {
                // Not installed; try the next one.
            }
        }
        start(context, Intent(Intent.ACTION_VIEW, uri))
    }

    /** Shares plain text, preferring WhatsApp so the teacher only picks the chat. */
    fun shareText(context: Context, text: String) {
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        for (pkg in listOf("com.whatsapp", "com.whatsapp.w4b")) {
            try {
                context.startActivity(Intent(send).setPackage(pkg))
                return
            } catch (e: ActivityNotFoundException) {
                // Not installed; try the next one.
            }
        }
        start(context, Intent.createChooser(send, "إرسال التقرير"))
    }

    /** Shares a file (e.g. a PDF report). With a phone, opens that parent's WhatsApp chat directly when possible. */
    fun shareFile(context: Context, file: File, mime: String, phone: String?, countryCode: String) {
        val uri = FileProvider.getUriForFile(context, context.packageName + ".files", file)
        val send = Intent(Intent.ACTION_SEND)
            .setType(mime)
            .putExtra(Intent.EXTRA_STREAM, uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        if (!phone.isNullOrBlank()) {
            val jid = waNumber(phone, countryCode) + "@s.whatsapp.net"
            for (pkg in listOf("com.whatsapp", "com.whatsapp.w4b")) {
                try {
                    context.startActivity(Intent(send).setPackage(pkg).putExtra("jid", jid))
                    return
                } catch (e: ActivityNotFoundException) {
                    // Try the next WhatsApp flavour, then fall back to the system chooser.
                }
            }
        }
        start(context, Intent.createChooser(send, "مشاركة الملف"))
    }

    private fun start(context: Context, intent: Intent) {
        try {
            context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(context, "لا يوجد تطبيق مناسب على الجهاز", Toast.LENGTH_SHORT).show()
        }
    }
}
