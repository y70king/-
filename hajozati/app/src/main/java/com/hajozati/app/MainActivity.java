package com.hajozati.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {

    private boolean showAll = false;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!Prefs.setupDone(this)) {
            startActivity(new Intent(this, SetupActivity.class));
            finish();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (Prefs.setupDone(this)) render();
    }

    private boolean hasAccess() {
        String flat = Settings.Secure.getString(getContentResolver(), "enabled_notification_listeners");
        if (flat == null) return false;
        ComponentName me = new ComponentName(this, WaListenerService.class);
        for (String s : flat.split(":")) {
            ComponentName cn = ComponentName.unflattenFromString(s);
            if (me.equals(cn)) return true;
        }
        return false;
    }

    private void render() {
        setTitle("حجوزاتي");
        LinearLayout root = Ui.page(this);

        // ---- header ----
        LinearLayout head = Ui.card(this);
        head.setBackground(Ui.round(this, Ui.PRIMARY, 16, 0));
        int idx = -1;
        for (int i = 0; i < Prefs.SPECIALTIES.length; i++) if (Prefs.SPECIALTIES[i].equals(Prefs.specialty(this))) idx = i;
        String icon = idx >= 0 ? Prefs.SPECIALTY_ICONS[idx] : "⚕️";
        head.addView(Ui.text(this, icon + "  " + Prefs.doctor(this), 20, Color.WHITE, true));
        head.addView(Ui.text(this, Prefs.specialty(this) + "  •  " + Prefs.appsLabel(this), 14,
                Color.parseColor("#CCFBF1"), false));
        int todayCount = BookingStore.countForDate(this, Prefs.today());
        head.addView(Ui.space(this, 6));
        head.addView(Ui.text(this, "حجوزات اليوم: " + todayCount, 16, Color.WHITE, true));
        root.addView(head);

        // ---- status ----
        LinearLayout st = Ui.card(this);
        boolean access = hasAccess();
        st.addView(Ui.title(this, "حالة الربط"));
        st.addView(Ui.text(this, access ? "✅ صلاحية قراءة الإشعارات مفعّلة" : "❌ صلاحية قراءة الإشعارات غير مفعّلة",
                15, access ? Ui.OK : Ui.DANGER, true));
        if (!access) {
            st.addView(Ui.muted(this, "يحتاج التطبيق هذه الصلاحية حتى يقرأ رسائل الواتساب ويرد عليها.\n"
                    + "إذا ظهرت رسالة «إعداد مقيّد» في أندرويد 13 أو أحدث: افتح «معلومات التطبيق» ← النقاط الثلاث (⋮) ← «السماح بالإعدادات المقيدة» ثم أعد المحاولة."));
            st.addView(Ui.primary(this, "تفعيل الصلاحية", v -> {
                try {
                    startActivity(new Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS"));
                } catch (Exception e) {
                    startActivity(new Intent(Settings.ACTION_SETTINGS));
                }
            }));
            st.addView(Ui.outline(this, "معلومات التطبيق (الإعدادات المقيّدة)", v ->
                    startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.parse("package:" + getPackageName())))));
        }
        Switch sw = new Switch(this);
        sw.setText("الرد التلقائي مفعّل");
        sw.setTextSize(16);
        sw.setTextColor(Ui.TEXT);
        sw.setChecked(Prefs.enabled(this));
        sw.setPadding(0, Ui.dp(this, 10), 0, 0);
        sw.setOnCheckedChangeListener((v, on) -> Prefs.sp(this).edit().putBoolean("enabled", on).apply());
        st.addView(sw);
        root.addView(st);

        // ---- actions ----
        LinearLayout act = Ui.card(this);
        act.addView(Ui.title(this, "الإعدادات"));
        act.addView(Ui.primary(this, "✏️ تعديل الرسائل والأسئلة", v -> startActivity(new Intent(this, MessagesActivity.class))));
        act.addView(Ui.outline(this, "🧪 تجربة الرد (محاكاة محادثة)", v -> startActivity(new Intent(this, SimulatorActivity.class))));
        act.addView(Ui.outline(this, "🩺 تغيير نوع الطبيب / الواتساب", v -> startActivity(new Intent(this, SetupActivity.class))));
        act.addView(Ui.outline(this, "📜 سجل النشاط", v -> new AlertDialog.Builder(this)
                .setTitle("سجل النشاط")
                .setMessage(Prefs.logText(this))
                .setPositiveButton("إغلاق", null)
                .setNeutralButton("مسح", (d, w) -> Prefs.sp(this).edit().remove("log").apply())
                .show()));
        act.addView(Ui.outline(this, "🔋 استثناء من توفير البطارية", v -> {
            try {
                startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            } catch (Exception e) {
                toast("افتح إعدادات البطارية يدوياً");
            }
        }));
        root.addView(act);

        // ---- bookings ----
        LinearLayout bk = Ui.card(this);
        bk.addView(Ui.title(this, "الحجوزات"));
        LinearLayout tabs = Ui.hbox(this);
        TextView tToday = tab("اليوم", !showAll);
        TextView tAll = tab("الكل", showAll);
        tToday.setOnClickListener(v -> { showAll = false; render(); });
        tAll.setOnClickListener(v -> { showAll = true; render(); });
        tabs.addView(tToday);
        tabs.addView(tAll);
        bk.addView(tabs);
        bk.addView(Ui.space(this, 8));

        List<JSONObject> list = BookingStore.all(this);
        String today = Prefs.today();
        StringBuilder shareText = new StringBuilder();
        int shown = 0;
        for (JSONObject o : list) {
            if (!showAll && !today.equals(o.optString("date"))) continue;
            shown++;
            bk.addView(bookingRow(o));
            shareText.append(BookingStore.describe(o)).append("\n\n");
        }
        if (shown == 0) {
            bk.addView(Ui.muted(this, showAll ? "لا توجد حجوزات بعد." : "لا توجد حجوزات اليوم."));
        } else {
            final String txt = shareText.toString();
            bk.addView(Ui.outline(this, "📤 مشاركة القائمة", v -> {
                Intent i = new Intent(Intent.ACTION_SEND);
                i.setType("text/plain");
                i.putExtra(Intent.EXTRA_TEXT, txt);
                startActivity(Intent.createChooser(i, "مشاركة الحجوزات"));
            }));
            if (showAll) {
                bk.addView(Ui.button(this, "🗑 حذف كل الحجوزات", Color.WHITE, Ui.DANGER, v ->
                        new AlertDialog.Builder(this).setMessage("حذف كل الحجوزات؟")
                                .setPositiveButton("حذف", (d, w) -> { BookingStore.clear(this); render(); })
                                .setNegativeButton("إلغاء", null).show()));
            }
        }
        root.addView(bk);
    }

    private TextView tab(String s, boolean sel) {
        TextView t = Ui.text(this, s, 15, sel ? Color.WHITE : Ui.PRIMARY, true);
        t.setGravity(Gravity.CENTER);
        int p = Ui.dp(this, 8);
        t.setPadding(p * 2, p, p * 2, p);
        t.setBackground(Ui.round(this, sel ? Ui.PRIMARY : Color.WHITE, 20, Ui.PRIMARY));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMarginEnd(Ui.dp(this, 8));
        t.setLayoutParams(lp);
        return t;
    }

    private LinearLayout bookingRow(JSONObject o) {
        LinearLayout row = Ui.vbox(this);
        int p = Ui.dp(this, 10);
        row.setPadding(p, p, p, p);
        row.setBackground(Ui.round(this, Color.parseColor("#F8FAFC"), 10, Color.parseColor("#E2E8F0")));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = Ui.dp(this, 8);
        row.setLayoutParams(lp);

        row.addView(Ui.text(this, "#" + o.optInt("number") + "   " + o.optString("name"), 16, Ui.TEXT, true));
        String time = new SimpleDateFormat("yyyy-MM-dd  hh:mm a", Locale.US).format(new Date(o.optLong("time")));
        row.addView(Ui.muted(this, o.optString("contact") + "  •  " + o.optString("app") + "  •  " + time));
        JSONObject ans = o.optJSONObject("answers");
        if (ans != null) {
            Iterator<String> it = ans.keys();
            while (it.hasNext()) {
                String k = it.next();
                row.addView(Ui.body(this, k + ": " + ans.optString(k)));
            }
        }
        final long id = o.optLong("id");
        final String desc = BookingStore.describe(o);
        row.setOnClickListener(v -> new AlertDialog.Builder(this)
                .setTitle(o.optString("name"))
                .setMessage(desc)
                .setPositiveButton("نسخ", (d, w) -> {
                    ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                    cm.setPrimaryClip(ClipData.newPlainText("booking", desc));
                    toast("تم النسخ");
                })
                .setNegativeButton("حذف", (d, w) -> { BookingStore.delete(this, id); render(); })
                .setNeutralButton("إغلاق", null)
                .show());
        return row;
    }

    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }
}
