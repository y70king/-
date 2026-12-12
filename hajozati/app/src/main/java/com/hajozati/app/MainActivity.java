package com.hajozati.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.content.ClipData;
import android.content.ComponentName;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class MainActivity extends Activity {
    public static final String EXTRA_DATE = "date";
    private static final int REQ_SAVE = 11;
    private static final int REQ_OPEN = 12;

    private String date;
    private boolean firstRender = true;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!Prefs.setupDone(this)) {
            startActivity(new Intent(this, SetupActivity.class));
            finish();
            return;
        }
        date = Prefs.today();
        readDate(getIntent());
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        readDate(i);
        firstRender = true;
    }

    private void readDate(Intent i) {
        if (i != null && i.getStringExtra(EXTRA_DATE) != null) date = i.getStringExtra(EXTRA_DATE);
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
            if (me.equals(ComponentName.unflattenFromString(s))) return true;
        }
        return false;
    }

    private String specialtyIcon() {
        for (int i = 0; i < Prefs.SPECIALTIES.length; i++) {
            if (Prefs.SPECIALTIES[i].equals(Prefs.specialty(this))) return Prefs.SPECIALTY_ICONS[i];
        }
        return "⚕️";
    }

    void render() {
        LinearLayout root = Ui.page(this, null);
        List<JSONObject> queue = BookingStore.forDate(this, date);
        int done = 0;
        for (JSONObject o : queue) if (o.optBoolean("done")) done++;

        root.addView(hero());

        // ---- stats ----
        List<View> stats = new ArrayList<>();
        stats.add(Ui.chip(this, String.valueOf(queue.size() - done), "بالانتظار", Ui.PRIMARY_LIGHT));
        stats.add(Ui.chip(this, String.valueOf(done), "تم", Ui.GOLD));
        stats.add(Ui.chip(this, String.valueOf(queue.size()), "المجموع", Ui.TEXT));
        LinearLayout statRow = Ui.grid(this, stats, 3);
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        slp.bottomMargin = Ui.dp(this, 10);
        statRow.setLayoutParams(slp);
        root.addView(statRow);

        root.addView(statusCard());
        root.addView(queueCard(queue));
        root.addView(backupCard());
        root.addView(toolsCard());

        if (firstRender) {
            Ui.enterAll(root);
            firstRender = false;
        }
    }

    private View hero() {
        LinearLayout h = Ui.hbox(this);
        h.setBackground(Ui.slab(this, 0xFF1E5A5A, 0xFF0F3038, 24, 7, 0x66D9BC86));
        int p = Ui.dp(this, 16);
        h.setPadding(p, p, p, p + Ui.dp(this, 7));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = Ui.dp(this, 8);
        lp.topMargin = Ui.dp(this, 6);
        h.setLayoutParams(lp);

        LinearLayout texts = Ui.vbox(this);
        TextView brand = Ui.text(this, "حجوزاتي", 13, Ui.GOLD, true);
        brand.setLetterSpacing(0.05f);
        texts.addView(brand);
        TextView name = Ui.text(this, Prefs.doctor(this), 23, Ui.TEXT, true);
        name.setShadowLayer(Ui.dp(this, 6), 0, Ui.dp(this, 2), 0x88000000);
        texts.addView(name);
        texts.addView(Ui.text(this, Prefs.specialty(this), 15, Ui.PRIMARY_LIGHT, false));
        texts.addView(Ui.text(this, "مرتبط مع: " + Prefs.appsLabel(this), 12, Ui.MUTED, false));
        h.addView(texts, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        Orb3DView orb = new Orb3DView(this);
        orb.setIcon(specialtyIcon());
        h.addView(orb, new LinearLayout.LayoutParams(Ui.dp(this, 118), Ui.dp(this, 128)));
        return h;
    }

    private View statusCard() {
        LinearLayout st = Ui.card(this);
        boolean access = hasAccess();
        LinearLayout row = Ui.hbox(this);
        TextView dot = Ui.text(this, "●", 18, access ? Ui.OK : Ui.DANGER, true);
        dot.setShadowLayer(Ui.dp(this, 8), 0, 0, access ? Ui.OK : Ui.DANGER);
        row.addView(dot);
        TextView label = Ui.text(this, access ? "  متصل — يقرأ الرسائل ويرد" : "  صلاحية قراءة الإشعارات غير مفعّلة",
                15, Ui.TEXT, true);
        row.addView(label, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        Switch sw = new Switch(this);
        sw.setChecked(Prefs.enabled(this));
        sw.setOnCheckedChangeListener((v, on) -> {
            Prefs.sp(this).edit().putBoolean("enabled", on).apply();
            toast(on ? "الرد التلقائي مفعّل" : "الرد التلقائي متوقف");
        });
        row.addView(sw);
        st.addView(row);
        st.addView(Ui.muted(this, "مفتاح الرد التلقائي"));
        if (!access) {
            st.addView(Ui.space(this, 6));
            st.addView(Ui.muted(this, "يحتاج التطبيق هذه الصلاحية حتى يقرأ رسائل الواتساب ويرد عليها.\n"
                    + "في أندرويد 13 أو أحدث إذا ظهر «إعداد مقيّد»: معلومات التطبيق ← (⋮) ← «السماح بالإعدادات المقيدة»."));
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
        return st;
    }

    // ------------------------------------------------------------------ queue

    private String dateLabel(String d) {
        try {
            Date dt = new SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(d);
            String day = new SimpleDateFormat("EEEE", new Locale("ar")).format(dt);
            String rel = d.equals(Prefs.today()) ? "اليوم • " : (d.equals(shift(Prefs.today(), 1)) ? "غداً • "
                    : (d.equals(shift(Prefs.today(), -1)) ? "أمس • " : ""));
            return rel + day + "\n" + d;
        } catch (Exception e) {
            return d;
        }
    }

    private static String shift(String d, int days) {
        try {
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
            Calendar cal = Calendar.getInstance();
            cal.setTime(f.parse(d));
            cal.add(Calendar.DAY_OF_MONTH, days);
            return f.format(cal.getTime());
        } catch (Exception e) {
            return d;
        }
    }

    private void pickDate(String current, DateCallback cb) {
        Calendar cal = Calendar.getInstance();
        try { cal.setTime(new SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(current)); } catch (Exception ignored) { }
        new DatePickerDialog(this, (v, y, m, d) ->
                cb.on(String.format(Locale.US, "%04d-%02d-%02d", y, m + 1, d)),
                cal.get(Calendar.YEAR), cal.get(Calendar.MONTH), cal.get(Calendar.DAY_OF_MONTH)).show();
    }

    interface DateCallback { void on(String date); }

    private View queueCard(List<JSONObject> queue) {
        LinearLayout card = Ui.card(this);
        card.addView(Ui.title(this, "🗂  قائمة المرضى"));

        LinearLayout nav = Ui.hbox(this);
        nav.addView(Ui.smallKey(this, "→", Ui.Style.SECONDARY, v -> { date = shift(date, -1); render(); }));
        TextView label = Ui.text(this, dateLabel(date), 15, Ui.TEXT, true);
        label.setGravity(Gravity.CENTER);
        label.setClickable(true);
        label.setOnClickListener(v -> pickDate(date, d -> { date = d; render(); }));
        nav.addView(label, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        nav.addView(Ui.smallKey(this, "←", Ui.Style.SECONDARY, v -> { date = shift(date, 1); render(); }));
        card.addView(nav);
        if (!date.equals(Prefs.today())) {
            TextView back = Ui.text(this, "↩ العودة إلى اليوم", 13, Ui.GOLD, true);
            back.setGravity(Gravity.CENTER);
            back.setPadding(0, Ui.dp(this, 6), 0, 0);
            back.setOnClickListener(v -> { date = Prefs.today(); render(); });
            card.addView(back);
        }
        card.addView(Ui.space(this, 8));
        card.addView(Ui.button(this, "＋  إضافة مريض يدوياً", Ui.Style.GOLD, v -> editDialog(null)));
        card.addView(Ui.space(this, 10));

        if (queue.isEmpty()) {
            TextView empty = Ui.text(this, "🌿\nلا يوجد مرضى في هذا اليوم", 15, Ui.MUTED, false);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(0, Ui.dp(this, 16), 0, Ui.dp(this, 16));
            card.addView(empty);
        }
        for (int i = 0; i < queue.size(); i++) {
            card.addView(patientRow(queue.get(i), i == 0, i == queue.size() - 1));
        }
        return card;
    }

    private View patientRow(JSONObject o, boolean first, boolean last) {
        final long id = o.optLong("id");
        boolean done = o.optBoolean("done");
        LinearLayout row = Ui.inner(this, false);

        LinearLayout top = Ui.hbox(this);
        top.addView(Ui.badge(this, done ? "✓" : String.valueOf(o.optInt("number")), done));
        LinearLayout info = Ui.vbox(this);
        info.setPadding(Ui.dp(this, 12), 0, 0, 0);
        TextView name = Ui.text(this, o.optString("name"), 17, done ? Ui.MUTED : Ui.TEXT, true);
        if (done) name.setPaintFlags(name.getPaintFlags() | android.graphics.Paint.STRIKE_THRU_TEXT_FLAG);
        info.addView(name);
        String time = new SimpleDateFormat("hh:mm a", Locale.US).format(new Date(o.optLong("time")));
        List<String> meta = new ArrayList<>();
        meta.add("#" + o.optInt("number"));
        if (!o.optString("contact").isEmpty()) meta.add(o.optString("contact"));
        if (!o.optString("app").isEmpty()) meta.add(o.optString("app"));
        meta.add(time);
        info.addView(Ui.muted(this, TextUtils.join("  •  ", meta)));
        for (Map.Entry<String, String> e : BookingStore.answers(o).entrySet()) {
            info.addView(Ui.text(this, e.getKey() + ": " + e.getValue(), 14, Ui.PRIMARY_LIGHT, false));
        }
        top.addView(info, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        row.addView(top);
        row.addView(Ui.space(this, 8));

        LinearLayout actions = Ui.hbox(this);
        TextView doneKey = Ui.button(this, done ? "↺ إرجاع" : "✓ تم", done ? Ui.Style.SECONDARY : Ui.Style.PRIMARY, v -> {
            BookingStore.setDone(this, id, !done);
            if (!done) toast("تم الانتهاء من " + o.optString("name"));
            render();
        });
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(0, Ui.dp(this, 46), 1f);
        actions.addView(doneKey, dlp);
        actions.addView(gap());
        TextView up = Ui.smallKey(this, "▲", Ui.Style.SECONDARY, v -> { if (BookingStore.move(this, id, -1)) render(); });
        TextView down = Ui.smallKey(this, "▼", Ui.Style.SECONDARY, v -> { if (BookingStore.move(this, id, 1)) render(); });
        up.setAlpha(first ? 0.35f : 1f);
        down.setAlpha(last ? 0.35f : 1f);
        actions.addView(up);
        actions.addView(gap());
        actions.addView(down);
        actions.addView(gap());
        actions.addView(Ui.smallKey(this, "✎", Ui.Style.SECONDARY, v -> editDialog(o)));
        actions.addView(gap());
        actions.addView(Ui.smallKey(this, "🗑", Ui.Style.DANGER, v -> new AlertDialog.Builder(this)
                .setMessage("حذف " + o.optString("name") + " من القائمة؟")
                .setPositiveButton("حذف", (d, w) -> { BookingStore.delete(this, id); render(); })
                .setNegativeButton("إلغاء", null).show()));
        row.addView(actions);

        if (done) row.setAlpha(0.72f);
        row.setOnClickListener(v -> editDialog(o));
        return row;
    }

    private View gap() {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(Ui.dp(this, 6), 1));
        return v;
    }

    /** Add (existing == null) or edit a patient. */
    private void editDialog(final JSONObject existing) {
        LinearLayout box = Ui.vbox(this);
        int p = Ui.dp(this, 18);
        box.setPadding(p, Ui.dp(this, 8), p, 0);

        box.addView(Ui.muted(this, "اسم المريض"));
        EditText name = Ui.input(this, "مثال: محمد علي", existing == null ? "" : existing.optString("name"), false);
        box.addView(name);
        box.addView(Ui.muted(this, "رقم الهاتف / ملاحظة"));
        EditText contact = Ui.input(this, "اختياري", existing == null ? "" : existing.optString("contact"), false);
        box.addView(contact);

        Map<String, String> answers = existing == null ? new LinkedHashMap<>() : BookingStore.answers(existing);
        List<String> labels = new ArrayList<>();
        for (Prefs.Question q : Prefs.questions(this)) labels.add(q.label);
        for (String k : answers.keySet()) if (!labels.contains(k)) labels.add(k);
        final Map<String, EditText> fields = new LinkedHashMap<>();
        for (String l : labels) {
            box.addView(Ui.muted(this, l));
            EditText e = Ui.input(this, l, answers.containsKey(l) ? answers.get(l) : "", false);
            fields.put(l, e);
            box.addView(e);
        }

        final String[] chosen = {existing == null ? date : existing.optString("date")};
        box.addView(Ui.muted(this, "اليوم"));
        TextView dateKey = Ui.outline(this, "📅  " + chosen[0], null);
        dateKey.setOnClickListener(v -> pickDate(chosen[0], d -> {
            chosen[0] = d;
            dateKey.setText("📅  " + d);
        }));
        box.addView(dateKey);
        box.addView(Ui.space(this, 10));

        ScrollView sv = new ScrollView(this);
        sv.addView(box);
        AlertDialog dlg = new AlertDialog.Builder(this)
                .setTitle(existing == null ? "إضافة مريض" : "تعديل بيانات المريض")
                .setView(sv)
                .setPositiveButton("حفظ", null)
                .setNegativeButton("إلغاء", null)
                .create();
        dlg.setOnShowListener(di -> dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String n = name.getText().toString().trim();
            if (n.isEmpty()) { toast("اكتب اسم المريض"); return; }
            Map<String, String> ans = new LinkedHashMap<>();
            for (Map.Entry<String, EditText> e : fields.entrySet()) {
                String val = e.getValue().getText().toString().trim();
                if (!val.isEmpty()) ans.put(e.getKey(), val);
            }
            String c = contact.getText().toString().trim();
            if (existing == null) {
                int num = BookingStore.addFull(this, n, c, "يدوي", ans, chosen[0]);
                toast("تمت إضافة " + n + " — رقم الدور " + num);
            } else {
                BookingStore.update(this, existing.optLong("id"), n, c, ans, chosen[0]);
                toast("تم حفظ التعديل");
            }
            date = chosen[0];
            dlg.dismiss();
            render();
        }));
        dlg.show();
    }

    // ------------------------------------------------------------------ backup

    private String backupName() {
        return "Hajozati-" + Prefs.today() + BookingStore.FILE_EXT;
    }

    private View backupCard() {
        LinearLayout card = Ui.card(this);
        card.addView(Ui.title(this, "🗄  النسخ والمشاركة"));
        card.addView(Ui.muted(this, "احفظ نسخة أو أرسلها لجهاز آخر. عند الضغط على الملف في الجهاز الآخر يفتح التطبيق ويعرض المرضى مباشرة."));
        card.addView(Ui.space(this, 6));
        List<View> items = new ArrayList<>();
        items.add(Ui.button(this, "💾 حفظ نسخة", Ui.Style.PRIMARY, v -> {
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("application/octet-stream");
            i.putExtra(Intent.EXTRA_TITLE, backupName());
            try { startActivityForResult(i, REQ_SAVE); } catch (Exception e) { toast("تعذر فتح مدير الملفات"); }
        }));
        items.add(Ui.button(this, "📤 مشاركة نسخة", Ui.Style.PRIMARY, v -> shareBackup()));
        items.add(Ui.outline(this, "📂 فتح نسخة", v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("*/*");
            try { startActivityForResult(i, REQ_OPEN); } catch (Exception e) { toast("تعذر فتح مدير الملفات"); }
        }));
        items.add(Ui.outline(this, "📝 مشاركة كنص", v -> shareText()));
        card.addView(Ui.grid(this, items, 2));
        return card;
    }

    private void shareBackup() {
        try {
            Uri uri = ShareProvider.write(this, backupName(), BookingStore.export(this).toString(1));
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("application/octet-stream");
            i.putExtra(Intent.EXTRA_STREAM, uri);
            i.putExtra(Intent.EXTRA_SUBJECT, "نسخة حجوزاتي " + Prefs.today());
            i.setClipData(ClipData.newRawUri("backup", uri));
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(Intent.createChooser(i, "مشاركة نسخة إلى جهاز آخر"));
        } catch (Exception e) {
            toast("تعذر إنشاء النسخة");
        }
    }

    private void shareText() {
        List<JSONObject> q = BookingStore.forDate(this, date);
        if (q.isEmpty()) { toast("لا يوجد مرضى في هذا اليوم"); return; }
        StringBuilder sb = new StringBuilder("قائمة مرضى " + Prefs.doctor(this) + " — " + date + "\n\n");
        for (JSONObject o : q) sb.append(BookingStore.describe(o)).append("\n\n");
        Intent i = new Intent(Intent.ACTION_SEND);
        i.setType("text/plain");
        i.putExtra(Intent.EXTRA_TEXT, sb.toString().trim());
        startActivity(Intent.createChooser(i, "مشاركة القائمة"));
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK || data == null || data.getData() == null) return;
        if (req == REQ_SAVE) {
            try (OutputStream out = getContentResolver().openOutputStream(data.getData())) {
                out.write(BookingStore.export(this).toString(1).getBytes(StandardCharsets.UTF_8));
                toast("تم حفظ النسخة ✓");
            } catch (Exception e) {
                toast("تعذر حفظ النسخة");
            }
        } else if (req == REQ_OPEN) {
            Intent i = new Intent(this, ImportActivity.class);
            i.setData(data.getData());
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(i);
        }
    }

    // ------------------------------------------------------------------ tools

    private View toolsCard() {
        LinearLayout card = Ui.card(this);
        card.addView(Ui.title(this, "⚙️  الإعدادات"));
        List<View> items = new ArrayList<>();
        items.add(tool("✏️", "الرسائل والأسئلة", v -> startActivity(new Intent(this, MessagesActivity.class))));
        items.add(tool("🧪", "تجربة الرد", v -> startActivity(new Intent(this, SimulatorActivity.class))));
        items.add(tool(specialtyIcon(), "نوع الطبيب والواتساب", v -> startActivity(new Intent(this, SetupActivity.class))));
        items.add(tool("📜", "سجل النشاط", v -> new AlertDialog.Builder(this)
                .setTitle("سجل النشاط")
                .setMessage(Prefs.logText(this))
                .setPositiveButton("إغلاق", null)
                .setNeutralButton("مسح", (d, w) -> Prefs.sp(this).edit().remove("log").apply())
                .show()));
        items.add(tool("🔋", "توفير البطارية", v -> {
            try {
                startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            } catch (Exception e) {
                toast("افتح إعدادات البطارية يدوياً");
            }
        }));
        items.add(tool("🗑", "حذف كل المرضى", v -> new AlertDialog.Builder(this)
                .setMessage("حذف كل المرضى من كل الأيام؟ (يُنصح بحفظ نسخة أولاً)")
                .setPositiveButton("حذف", (d, w) -> { BookingStore.clear(this); render(); })
                .setNegativeButton("إلغاء", null).show()));
        card.addView(Ui.grid(this, items, 2));
        return card;
    }

    private View tool(String icon, String label, View.OnClickListener l) {
        LinearLayout t = Ui.inner(this, false);
        t.setGravity(Gravity.CENTER);
        TextView ic = Ui.text(this, icon, 26, Ui.TEXT, false);
        ic.setGravity(Gravity.CENTER);
        TextView tx = Ui.text(this, label, 13, Ui.TEXT, true);
        tx.setGravity(Gravity.CENTER);
        t.addView(ic);
        t.addView(tx);
        t.setOnClickListener(l);
        t.setMinimumHeight(Ui.dp(this, 96));
        return t;
    }

    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }
}
