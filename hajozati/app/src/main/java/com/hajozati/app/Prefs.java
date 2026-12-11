package com.hajozati.app;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/** All app settings and editable message templates. */
public final class Prefs {
    public static final String PKG_WA = "com.whatsapp";
    public static final String PKG_W4B = "com.whatsapp.w4b";

    public static final String[] SPECIALTIES = {
            "طبيب أسنان", "طبيب أطفال", "أنف وأذن وحنجرة", "باطنية", "جلدية",
            "عيون", "نسائية وتوليد", "عظام وكسور", "قلبية", "جملة عصبية",
            "طب نفسي", "مسالك بولية", "طبيب عام", "أخرى"
    };
    public static final String[] SPECIALTY_ICONS = {
            "🦷", "👶", "👂", "🩺", "🧴", "👁️", "🤰", "🦴", "❤️", "🧠", "🧘", "💧", "⚕️", "➕"
    };

    public static final String DEF_WELCOME =
            "أهلاً وسهلاً بكم في عيادة {doctor} 🌷\n"
                    + "اختصاص: {specialty}\n\n"
                    + "لطلب حجز موعد اكتب كلمة (حجز) ثم اسم المريض\n"
                    + "مثال: حجز محمد علي";
    public static final String DEF_KEYWORDS = "حجز";
    public static final String DEF_ASK_NAME = "يرجى كتابة اسم المريض الكامل ✍️";
    public static final String DEF_CONFIRM =
            "✅ تم حجز موعد باسم: {name}\n"
                    + "رقمك في الدور: {number}\n"
                    + "في انتظارك 🌷";
    public static final String DEF_CANCEL_KW = "الغاء";
    public static final String DEF_CANCEL_MSG = "تم إلغاء طلب الحجز. لطلب حجز جديد اكتب: حجز ثم اسم المريض";

    private Prefs() {}

    public static SharedPreferences sp(Context c) {
        return c.getSharedPreferences("hajozati", Context.MODE_PRIVATE);
    }

    public static String today() {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
    }

    public static boolean setupDone(Context c) { return sp(c).getBoolean("setup_done", false); }

    public static String specialty(Context c) { return sp(c).getString("specialty", SPECIALTIES[0]); }
    public static String doctor(Context c) { return sp(c).getString("doctor", "الدكتور"); }

    public static boolean useWa(Context c) { return sp(c).getBoolean("use_wa", true); }
    public static boolean useW4b(Context c) { return sp(c).getBoolean("use_w4b", false); }

    public static boolean enabled(Context c) { return sp(c).getBoolean("enabled", true); }
    public static boolean replyGroups(Context c) { return sp(c).getBoolean("groups", false); }

    public static String welcome(Context c) { return sp(c).getString("welcome", DEF_WELCOME); }
    public static String keywords(Context c) { return sp(c).getString("keywords", DEF_KEYWORDS); }
    public static String askName(Context c) { return sp(c).getString("ask_name", DEF_ASK_NAME); }
    public static String confirm(Context c) { return sp(c).getString("confirm", DEF_CONFIRM); }
    public static String cancelKw(Context c) { return sp(c).getString("cancel_kw", DEF_CANCEL_KW); }
    public static String cancelMsg(Context c) { return sp(c).getString("cancel_msg", DEF_CANCEL_MSG); }

    public static String appsLabel(Context c) {
        boolean a = useWa(c), b = useW4b(c);
        if (a && b) return "واتساب + واتساب الأعمال";
        if (b) return "واتساب الأعمال";
        if (a) return "واتساب";
        return "لا شيء";
    }

    public static String appName(String pkg) {
        if (PKG_W4B.equals(pkg)) return "واتساب الأعمال";
        if (PKG_WA.equals(pkg)) return "واتساب";
        return "تجربة";
    }

    // ---------- extra questions (extra booking fields) ----------
    public static final class Question {
        public String label;     // field name shown in the bookings list, e.g. "العمر"
        public String question;  // the text sent to the patient, e.g. "كم عمر المريض؟"
        public Question(String l, String q) { label = l; question = q; }
    }

    public static List<Question> questions(Context c) {
        List<Question> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(sp(c).getString("questions", "[]"));
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.getJSONObject(i);
                out.add(new Question(o.optString("label"), o.optString("question")));
            }
        } catch (Exception ignored) { }
        return out;
    }

    public static void saveQuestions(Context c, List<Question> qs) {
        JSONArray a = new JSONArray();
        try {
            for (Question q : qs) {
                JSONObject o = new JSONObject();
                o.put("label", q.label);
                o.put("question", q.question);
                a.put(o);
            }
        } catch (Exception ignored) { }
        sp(c).edit().putString("questions", a.toString()).apply();
    }

    // ---------- activity log ----------
    public static void log(Context c, String line) {
        try {
            JSONArray a = new JSONArray(sp(c).getString("log", "[]"));
            String t = new SimpleDateFormat("MM-dd HH:mm", Locale.US).format(new Date());
            JSONArray b = new JSONArray();
            b.put(t + "  " + line);
            for (int i = 0; i < a.length() && i < 79; i++) b.put(a.get(i));
            sp(c).edit().putString("log", b.toString()).apply();
        } catch (Exception ignored) { }
    }

    public static String logText(Context c) {
        StringBuilder sb = new StringBuilder();
        try {
            JSONArray a = new JSONArray(sp(c).getString("log", "[]"));
            for (int i = 0; i < a.length(); i++) sb.append(a.getString(i)).append("\n\n");
        } catch (Exception ignored) { }
        return sb.length() == 0 ? "لا يوجد نشاط بعد" : sb.toString();
    }
}
