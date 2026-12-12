package com.hajozati.app;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * Bookings (patients) stored as JSON in SharedPreferences.
 * Each day has its own queue: "number" is the position in that day's queue (1..n).
 */
public final class BookingStore {
    public static final String FILE_EXT = ".hjz";

    private BookingStore() {}

    public static List<JSONObject> all(Context c) {
        List<JSONObject> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(Prefs.sp(c).getString("bookings", "[]"));
            for (int i = 0; i < a.length(); i++) out.add(a.getJSONObject(i));
        } catch (Exception ignored) { }
        return out;
    }

    private static void save(Context c, List<JSONObject> list) {
        JSONArray a = new JSONArray();
        for (JSONObject o : list) a.put(o);
        Prefs.sp(c).edit().putString("bookings", a.toString()).apply();
    }

    private static List<JSONObject> sortedForDate(List<JSONObject> list, String date) {
        List<JSONObject> out = new ArrayList<>();
        for (JSONObject o : list) if (date.equals(o.optString("date"))) out.add(o);
        Collections.sort(out, (x, y) -> {
            int d = Integer.compare(x.optInt("number"), y.optInt("number"));
            return d != 0 ? d : Long.compare(x.optLong("time"), y.optLong("time"));
        });
        return out;
    }

    /** The queue of a day, in order. */
    public static List<JSONObject> forDate(Context c, String date) {
        return sortedForDate(all(c), date);
    }

    public static int countForDate(Context c, String date) {
        return forDate(c, date).size();
    }

    private static void renumber(List<JSONObject> list, String date) {
        int n = 1;
        for (JSONObject o : sortedForDate(list, date)) put(o, "number", n++);
    }

    private static JSONObject find(List<JSONObject> list, long id) {
        for (JSONObject o : list) if (o.optLong("id") == id) return o;
        return null;
    }

    private static long newId(List<JSONObject> list) {
        long id = System.currentTimeMillis();
        while (find(list, id) != null) id++;
        return id;
    }

    /** Booking from WhatsApp: today, at the end of the queue. Returns its queue number. */
    public static int add(Context c, String name, String contact, String pkg, Map<String, String> answers) {
        return addFull(c, name, contact, Prefs.appName(pkg), answers, Prefs.today());
    }

    public static int addFull(Context c, String name, String contact, String source,
                              Map<String, String> answers, String date) {
        List<JSONObject> list = all(c);
        int number = sortedForDate(list, date).size() + 1;
        JSONObject o = new JSONObject();
        put(o, "id", newId(list));
        put(o, "date", date);
        put(o, "time", System.currentTimeMillis());
        put(o, "number", number);
        put(o, "name", name);
        put(o, "contact", contact == null ? "" : contact);
        put(o, "app", source);
        put(o, "done", false);
        put(o, "answers", toJson(answers));
        list.add(o);
        save(c, list);
        return number;
    }

    public static void update(Context c, long id, String name, String contact, Map<String, String> answers, String date) {
        List<JSONObject> list = all(c);
        JSONObject o = find(list, id);
        if (o == null) return;
        put(o, "name", name);
        put(o, "contact", contact);
        put(o, "answers", toJson(answers));
        String old = o.optString("date");
        if (date != null && !date.equals(old)) {
            put(o, "date", date);
            put(o, "number", Integer.MAX_VALUE); // goes to the end of the new day's queue
            renumber(list, old);
            renumber(list, date);
        }
        save(c, list);
    }

    public static void setDone(Context c, long id, boolean done) {
        List<JSONObject> list = all(c);
        JSONObject o = find(list, id);
        if (o == null) return;
        put(o, "done", done);
        put(o, "doneTime", done ? System.currentTimeMillis() : 0);
        save(c, list);
    }

    /** Moves a patient up (delta = -1) or down (delta = +1) in the day's queue. */
    public static boolean move(Context c, long id, int delta) {
        List<JSONObject> list = all(c);
        JSONObject o = find(list, id);
        if (o == null) return false;
        String date = o.optString("date");
        renumber(list, date);
        List<JSONObject> q = sortedForDate(list, date);
        int i = q.indexOf(o);
        int j = i + delta;
        if (i < 0 || j < 0 || j >= q.size()) return false;
        JSONObject other = q.get(j);
        int a = o.optInt("number");
        put(o, "number", other.optInt("number"));
        put(other, "number", a);
        save(c, list);
        return true;
    }

    public static void delete(Context c, long id) {
        List<JSONObject> list = all(c);
        JSONObject o = find(list, id);
        if (o == null) return;
        list.remove(o);
        renumber(list, o.optString("date"));
        save(c, list);
    }

    public static void clear(Context c) {
        Prefs.sp(c).edit().putString("bookings", "[]").apply();
    }

    /** All dates having bookings, newest first. */
    public static List<String> dates(List<JSONObject> list) {
        TreeSet<String> s = new TreeSet<>(Collections.reverseOrder());
        for (JSONObject o : list) s.add(o.optString("date"));
        return new ArrayList<>(s);
    }

    public static Map<String, String> answers(JSONObject o) {
        Map<String, String> m = new LinkedHashMap<>();
        JSONObject a = o.optJSONObject("answers");
        if (a != null) {
            Iterator<String> it = a.keys();
            while (it.hasNext()) {
                String k = it.next();
                m.put(k, a.optString(k));
            }
        }
        return m;
    }

    public static String describe(JSONObject o) {
        StringBuilder sb = new StringBuilder();
        sb.append("#").append(o.optInt("number")).append("  ").append(o.optString("name"));
        if (o.optBoolean("done")) sb.append("  ✓");
        sb.append("\nالتاريخ: ").append(o.optString("date"));
        String contact = o.optString("contact");
        if (!contact.isEmpty() || !o.optString("app").isEmpty()) {
            sb.append("\nمن: ").append(contact).append(" (").append(o.optString("app")).append(")");
        }
        for (Map.Entry<String, String> e : answers(o).entrySet()) {
            sb.append("\n").append(e.getKey()).append(": ").append(e.getValue());
        }
        return sb.toString();
    }

    // ------------------------------------------------------------------ backup files

    /** The whole backup: patients + messages/settings. */
    public static JSONObject export(Context c) {
        JSONObject o = new JSONObject();
        put(o, "app", "hajozati");
        put(o, "version", 1);
        put(o, "exported", System.currentTimeMillis());
        put(o, "doctor", Prefs.doctor(c));
        put(o, "specialty", Prefs.specialty(c));
        JSONArray b = new JSONArray();
        for (JSONObject x : all(c)) b.put(x);
        put(o, "bookings", b);
        JSONObject s = new JSONObject();
        for (Map.Entry<String, ?> e : Prefs.sp(c).getAll().entrySet()) {
            String k = e.getKey();
            if ("bookings".equals(k) || "log".equals(k)) continue;
            put(s, k, e.getValue());
        }
        put(o, "settings", s);
        return o;
    }

    /** Parses a backup file; returns null if it is not a Hajozati backup. */
    public static JSONObject parse(String text) {
        try {
            JSONObject o = new JSONObject(text.trim());
            if (!"hajozati".equals(o.optString("app")) || o.optJSONArray("bookings") == null) return null;
            return o;
        } catch (Exception e) {
            return null;
        }
    }

    public static List<JSONObject> bookingsOf(JSONObject backup) {
        List<JSONObject> out = new ArrayList<>();
        JSONArray a = backup.optJSONArray("bookings");
        if (a != null) for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o != null && !o.optString("name").isEmpty()) out.add(o);
        }
        return out;
    }

    /** Imports patients. replace=true wipes the current list first; otherwise same ids are updated. */
    public static int importBookings(Context c, JSONObject backup, boolean replace) {
        List<JSONObject> list = replace ? new ArrayList<>() : all(c);
        List<JSONObject> incoming = bookingsOf(backup);
        TreeSet<String> touched = new TreeSet<>();
        for (JSONObject o : incoming) {
            if (o.optString("date").isEmpty()) put(o, "date", Prefs.today());
            long id = o.optLong("id");
            JSONObject existing = id == 0 ? null : find(list, id);
            if (existing != null) list.remove(existing);
            if (id == 0) put(o, "id", newId(list));
            list.add(o);
            touched.add(o.optString("date"));
        }
        for (String d : touched) renumber(list, d);
        save(c, list);
        return incoming.size();
    }

    /** Restores messages, questions and doctor settings from a backup. */
    public static void importSettings(Context c, JSONObject backup) {
        JSONObject s = backup.optJSONObject("settings");
        if (s == null) return;
        SharedPreferences.Editor ed = Prefs.sp(c).edit();
        Iterator<String> it = s.keys();
        while (it.hasNext()) {
            String k = it.next();
            if ("bookings".equals(k) || "log".equals(k)) continue;
            Object v = s.opt(k);
            if (v instanceof Boolean) ed.putBoolean(k, (Boolean) v);
            else if (v != null) ed.putString(k, String.valueOf(v));
        }
        ed.apply();
    }

    // ------------------------------------------------------------------ helpers

    private static JSONObject toJson(Map<String, String> m) {
        JSONObject a = new JSONObject();
        if (m != null) for (Map.Entry<String, String> e : m.entrySet()) put(a, e.getKey(), e.getValue());
        return a;
    }

    private static void put(JSONObject o, String k, Object v) {
        try { o.put(k, v); } catch (Exception ignored) { }
    }
}
