package com.hajozati.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Parcelable;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/** Opened when the user taps a .hjz backup file (or shares it to the app). */
public class ImportActivity extends Activity {
    private JSONObject backup;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Uri uri = getIntent().getData();
        if (uri == null) {
            Parcelable p = getIntent().getParcelableExtra(Intent.EXTRA_STREAM);
            if (p instanceof Uri) uri = (Uri) p;
        }
        String text = uri == null ? null : read(uri);
        backup = text == null ? null : BookingStore.parse(text);
        render();
    }

    private String read(Uri uri) {
        try (InputStream in = getContentResolver().openInputStream(uri)) {
            if (in == null) return null;
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > 10 * 1024 * 1024) return null;
            }
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        } catch (Exception e) {
            return null;
        }
    }

    private void render() {
        LinearLayout root = Ui.page(this, "فتح نسخة حجوزاتي");
        if (backup == null) {
            LinearLayout c = Ui.card(this);
            TextView t = Ui.text(this, "⚠️\nهذا الملف ليس نسخة من تطبيق حجوزاتي أو أنه تالف.", 16, Ui.TEXT, true);
            t.setGravity(Gravity.CENTER);
            c.addView(t);
            c.addView(Ui.primary(this, "فتح التطبيق", v -> openMain(null)));
            root.addView(c);
            Ui.enterAll(root);
            return;
        }

        List<JSONObject> patients = BookingStore.bookingsOf(backup);
        List<String> dates = BookingStore.dates(patients);

        LinearLayout info = Ui.card(this);
        info.addView(Ui.title(this, "📦  محتوى النسخة"));
        info.addView(Ui.body(this, "العيادة: " + backup.optString("doctor") + " — " + backup.optString("specialty")));
        long ts = backup.optLong("exported");
        if (ts > 0) {
            info.addView(Ui.muted(this, "تاريخ النسخة: "
                    + new SimpleDateFormat("yyyy-MM-dd  hh:mm a", Locale.US).format(new Date(ts))));
        }
        info.addView(Ui.text(this, "عدد المرضى: " + patients.size() + "  •  عدد الأيام: " + dates.size(),
                15, Ui.GOLD, true));
        root.addView(info);

        LinearLayout act = Ui.card(this);
        act.addView(Ui.title(this, "ماذا تريد أن تفعل؟"));
        boolean fresh = !Prefs.setupDone(this);
        if (fresh && backup.optJSONObject("settings") != null) {
            act.addView(Ui.button(this, "⚙️ استعادة كاملة (المرضى + الرسائل والإعدادات)", Ui.Style.GOLD, v -> {
                BookingStore.importSettings(this, backup);
                Prefs.sp(this).edit().putBoolean("setup_done", true).apply();
                done(BookingStore.importBookings(this, backup, true), dates);
            }));
        }
        act.addView(Ui.primary(this, "➕ عرض المرضى وإضافتهم إلى قائمتي", v ->
                done(BookingStore.importBookings(this, backup, false), dates)));
        act.addView(Ui.outline(this, "♻️ استبدال قائمتي بهذه النسخة", v ->
                new android.app.AlertDialog.Builder(this)
                        .setMessage("سيتم حذف قائمة المرضى الحالية واستبدالها بالنسخة. متابعة؟")
                        .setPositiveButton("استبدال", (d, w) -> done(BookingStore.importBookings(this, backup, true), dates))
                        .setNegativeButton("إلغاء", null).show()));
        if (!fresh && backup.optJSONObject("settings") != null) {
            act.addView(Ui.outline(this, "⚙️ استعادة الرسائل والإعدادات أيضاً", v -> {
                BookingStore.importSettings(this, backup);
                done(BookingStore.importBookings(this, backup, false), dates);
            }));
        }
        root.addView(act);

        LinearLayout prev = Ui.card(this);
        prev.addView(Ui.title(this, "👥  المرضى في النسخة"));
        int shown = 0;
        for (String d : dates) {
            prev.addView(Ui.text(this, "📅 " + d, 14, Ui.GOLD, true));
            List<JSONObject> day = new ArrayList<>();
            for (JSONObject o : patients) if (d.equals(o.optString("date"))) day.add(o);
            day.sort((x, y) -> Integer.compare(x.optInt("number"), y.optInt("number")));
            for (JSONObject o : day) {
                if (shown++ >= 60) break;
                LinearLayout row = Ui.hbox(this);
                row.setPadding(0, Ui.dp(this, 4), 0, Ui.dp(this, 4));
                boolean dn = o.optBoolean("done");
                row.addView(Ui.badge(this, dn ? "✓" : String.valueOf(o.optInt("number")), dn));
                TextView n = Ui.text(this, "   " + o.optString("name"), 16, dn ? Ui.MUTED : Ui.TEXT, true);
                row.addView(n);
                prev.addView(row);
            }
            prev.addView(Ui.space(this, 6));
        }
        if (shown > 60) prev.addView(Ui.muted(this, "… والمزيد"));
        root.addView(prev);
        Ui.enterAll(root);
    }

    private void done(int count, List<String> dates) {
        Toast.makeText(this, "تم استيراد " + count + " مريض ✓", Toast.LENGTH_LONG).show();
        String today = Prefs.today();
        String target = dates.contains(today) || dates.isEmpty() ? today : dates.get(0);
        openMain(target);
    }

    private void openMain(String date) {
        Intent i = new Intent(this, MainActivity.class);
        if (date != null) i.putExtra(MainActivity.EXTRA_DATE, date);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        startActivity(i);
        finish();
    }
}
