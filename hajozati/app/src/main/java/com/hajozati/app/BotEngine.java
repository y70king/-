package com.hajozati.app;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONObject;

import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The auto-reply logic, independent of WhatsApp so it can also be tested in the simulator.
 *
 * Per conversation and per day:
 *  - the welcome message is sent once, on the first message of the day;
 *  - "حجز <name>" starts a booking; extra questions are then asked one by one;
 *  - when all answers are in, the booking is saved and the confirmation is sent.
 */
public final class BotEngine {
    private static final int IDLE = -2;
    private static final int ASK_NAME = -1;

    private BotEngine() {}

    private static SharedPreferences conv(Context c) {
        return c.getSharedPreferences("conversations", Context.MODE_PRIVATE);
    }

    public static void resetConversation(Context c, String key) {
        conv(c).edit().remove(key).apply();
    }

    /**
     * @return the reply text to send, or null when nothing should be sent.
     */
    public static String handle(Context c, String key, String contact, String pkg, String text, boolean save) {
        String today = Prefs.today();
        JSONObject st;
        try {
            st = new JSONObject(conv(c).getString(key, "{}"));
        } catch (Exception e) {
            st = new JSONObject();
        }
        int step = st.optInt("step", IDLE);
        // A pending booking from a previous day is dropped.
        if (!today.equals(st.optString("stateDate"))) step = IDLE;

        StringBuilder out = new StringBuilder();
        if (!today.equals(st.optString("welcomeDate"))) {
            out.append(fill(c, Prefs.welcome(c), null, 0));
            put(st, "welcomeDate", today);
        }

        String clean = clean(text);
        String cmp = norm(clean);
        Map<String, String> answers = readAnswers(st);
        String name = st.optString("name");

        if (step != IDLE && matchesKeyword(cmp, Prefs.cancelKw(c)) != null) {
            step = IDLE;
            add(out, fill(c, Prefs.cancelMsg(c), null, 0));
        } else if (step == ASK_NAME) {
            name = clean;
            step = 0;
            step = advance(c, out, step, name, answers, contact, pkg, save);
        } else if (step >= 0) {
            List<Prefs.Question> qs = Prefs.questions(c);
            if (step < qs.size()) answers.put(qs.get(step).label, clean);
            step++;
            step = advance(c, out, step, name, answers, contact, pkg, save);
        } else {
            String rest = null;
            for (String kw : Prefs.keywords(c).split("[,،\\n]")) {
                rest = matchesKeyword(cmp, kw);
                if (rest != null) {
                    rest = clean.substring(clean.length() - rest.length());
                    break;
                }
            }
            if (rest != null) {
                rest = rest.replaceAll("^[\\s:：\\-–_.,،]+", "").trim();
                answers.clear();
                if (rest.isEmpty()) {
                    step = ASK_NAME;
                    add(out, fill(c, Prefs.askName(c), null, 0));
                } else {
                    name = rest;
                    step = advance(c, out, 0, name, answers, contact, pkg, save);
                }
            }
        }

        put(st, "step", step);
        put(st, "stateDate", today);
        put(st, "name", step == IDLE ? "" : name);
        writeAnswers(st, step == IDLE ? new LinkedHashMap<>() : answers);
        conv(c).edit().putString(key, st.toString()).apply();

        return out.length() == 0 ? null : out.toString();
    }

    /** Asks the next question, or saves the booking when no question is left. */
    private static int advance(Context c, StringBuilder out, int step, String name,
                               Map<String, String> answers, String contact, String pkg, boolean save) {
        List<Prefs.Question> qs = Prefs.questions(c);
        if (step < qs.size()) {
            add(out, fill(c, qs.get(step).question, name, 0));
            return step;
        }
        int number;
        if (save) {
            number = BookingStore.add(c, name, contact, pkg, answers);
            Prefs.log(c, "📅 حجز جديد: " + name + " (" + Prefs.appName(pkg) + ")");
        } else {
            number = BookingStore.countForDate(c, Prefs.today()) + 1;
        }
        String msg = Prefs.confirm(c);
        for (Map.Entry<String, String> e : answers.entrySet()) {
            msg = msg.replace("{" + e.getKey() + "}", e.getValue());
        }
        add(out, fill(c, msg, name, number));
        return IDLE;
    }

    public static String fill(Context c, String tpl, String name, int number) {
        String s = tpl
                .replace("{doctor}", Prefs.doctor(c))
                .replace("{specialty}", Prefs.specialty(c))
                .replace("{date}", Prefs.today());
        if (name != null) s = s.replace("{name}", name);
        if (number > 0) s = s.replace("{number}", String.valueOf(number));
        return s;
    }

    private static void add(StringBuilder out, String s) {
        if (out.length() > 0) out.append("\n\n");
        out.append(s);
    }

    /**
     * If {@code cmp} starts with the keyword (as a whole word), returns what follows it
     * (possibly empty); otherwise null.
     */
    static String matchesKeyword(String cmp, String keyword) {
        String kw = norm(clean(keyword));
        if (kw.isEmpty() || !cmp.startsWith(kw)) return null;
        String rest = cmp.substring(kw.length());
        if (!rest.isEmpty() && Character.isLetterOrDigit(rest.charAt(0))) return null;
        return rest;
    }

    /** Removes Arabic diacritics and tatweel, collapses spaces. Keeps the text length-stable for norm(). */
    static String clean(String s) {
        if (s == null) return "";
        return s.replaceAll("[\\u064B-\\u065F\\u0670\\u0640\\u200E\\u200F\\u202A-\\u202E]", "")
                .replaceAll("\\s+", " ")
                .trim();
    }

    /** Same length as the input: only maps letters one-to-one. */
    static String norm(String s) {
        char[] a = s.toCharArray();
        for (int i = 0; i < a.length; i++) {
            char ch = Character.toLowerCase(a[i]);
            switch (ch) {
                case 'أ': case 'إ': case 'آ': ch = 'ا'; break;
                case 'ى': ch = 'ي'; break;
                case 'ة': ch = 'ه'; break;
                default: break;
            }
            a[i] = ch;
        }
        return new String(a);
    }

    private static void put(JSONObject o, String k, Object v) {
        try { o.put(k, v); } catch (Exception ignored) { }
    }

    private static Map<String, String> readAnswers(JSONObject st) {
        Map<String, String> m = new LinkedHashMap<>();
        JSONObject a = st.optJSONObject("answers");
        if (a != null) {
            Iterator<String> it = a.keys();
            while (it.hasNext()) {
                String k = it.next();
                m.put(k, a.optString(k));
            }
        }
        return m;
    }

    private static void writeAnswers(JSONObject st, Map<String, String> m) {
        JSONObject a = new JSONObject();
        for (Map.Entry<String, String> e : m.entrySet()) put(a, e.getKey(), e.getValue());
        put(st, "answers", a);
    }
}
