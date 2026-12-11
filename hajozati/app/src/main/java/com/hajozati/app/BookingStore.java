package com.hajozati.app;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

/** Stores bookings as a JSON array in SharedPreferences (newest first). */
public final class BookingStore {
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

    public static int countForDate(Context c, String date) {
        int n = 0;
        for (JSONObject o : all(c)) if (date.equals(o.optString("date"))) n++;
        return n;
    }

    /** Adds a booking and returns its number in today's queue. */
    public static int add(Context c, String name, String contact, String pkg, Map<String, String> answers) {
        String date = Prefs.today();
        int number = countForDate(c, date) + 1;
        try {
            JSONObject o = new JSONObject();
            o.put("id", System.currentTimeMillis());
            o.put("date", date);
            o.put("time", System.currentTimeMillis());
            o.put("number", number);
            o.put("name", name);
            o.put("contact", contact);
            o.put("app", Prefs.appName(pkg));
            JSONObject ans = new JSONObject();
            for (Map.Entry<String, String> e : answers.entrySet()) ans.put(e.getKey(), e.getValue());
            o.put("answers", ans);
            List<JSONObject> list = all(c);
            list.add(0, o);
            save(c, list);
        } catch (Exception ignored) { }
        return number;
    }

    public static void delete(Context c, long id) {
        List<JSONObject> list = all(c);
        Iterator<JSONObject> it = list.iterator();
        while (it.hasNext()) if (it.next().optLong("id") == id) it.remove();
        save(c, list);
    }

    public static void clear(Context c) {
        Prefs.sp(c).edit().putString("bookings", "[]").apply();
    }

    public static String describe(JSONObject o) {
        StringBuilder sb = new StringBuilder();
        sb.append("#").append(o.optInt("number")).append("  ").append(o.optString("name"));
        sb.append("\nالتاريخ: ").append(o.optString("date"));
        sb.append("\nمن: ").append(o.optString("contact")).append(" (").append(o.optString("app")).append(")");
        JSONObject ans = o.optJSONObject("answers");
        if (ans != null) {
            Iterator<String> keys = ans.keys();
            while (keys.hasNext()) {
                String k = keys.next();
                sb.append("\n").append(k).append(": ").append(ans.optString(k));
            }
        }
        return sb.toString();
    }
}
