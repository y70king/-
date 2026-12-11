package com.hajozati.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/** First-run wizard: 1) doctor specialty  2) which WhatsApp to link. */
public class SetupActivity extends Activity {

    private int step = 1;
    private int chosenSpecialty = -1;
    private int chosenApp = -1; // 0 normal, 1 business, 2 both

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        String sp = Prefs.specialty(this);
        for (int i = 0; i < Prefs.SPECIALTIES.length; i++) if (Prefs.SPECIALTIES[i].equals(sp)) chosenSpecialty = i;
        if (Prefs.setupDone(this) && chosenSpecialty < 0) chosenSpecialty = Prefs.SPECIALTIES.length - 1;
        if (Prefs.setupDone(this)) {
            boolean a = Prefs.useWa(this), w = Prefs.useW4b(this);
            chosenApp = a && w ? 2 : (w ? 1 : 0);
        }
        render();
    }

    @Override
    public void onBackPressed() {
        if (step == 2) { step = 1; render(); } else super.onBackPressed();
    }

    private void render() {
        setTitle(step == 1 ? "الخطوة ١: نوع الطبيب" : "الخطوة ٢: ربط واتساب");
        LinearLayout root = Ui.page(this);
        if (step == 1) renderSpecialty(root); else renderApps(root);
    }

    private void renderSpecialty(LinearLayout root) {
        root.addView(Ui.title(this, "أهلاً بك في حجوزاتي 👋"));
        root.addView(Ui.muted(this, "اختر نوع الطبيب / الاختصاص:"));
        root.addView(Ui.space(this, 8));

        GridLayout grid = new GridLayout(this);
        grid.setColumnCount(2);
        grid.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        final EditText other = Ui.input(this, "اكتب الاختصاص", "", false);
        for (int i = 0; i < Prefs.SPECIALTIES.length; i++) {
            final int idx = i;
            LinearLayout tile = Ui.vbox(this);
            tile.setGravity(Gravity.CENTER);
            int p = Ui.dp(this, 10);
            tile.setPadding(p, p, p, p);
            boolean sel = i == chosenSpecialty;
            tile.setBackground(Ui.round(this, sel ? Ui.PRIMARY_LIGHT : Color.WHITE, 14,
                    sel ? Ui.PRIMARY : Color.parseColor("#E2E8F0")));
            TextView icon = Ui.text(this, Prefs.SPECIALTY_ICONS[i], 28, Ui.TEXT, false);
            icon.setGravity(Gravity.CENTER);
            TextView name = Ui.text(this, Prefs.SPECIALTIES[i], 14, Ui.TEXT, true);
            name.setGravity(Gravity.CENTER);
            tile.addView(icon);
            tile.addView(name);
            GridLayout.LayoutParams lp = new GridLayout.LayoutParams(
                    GridLayout.spec(GridLayout.UNDEFINED, 1f), GridLayout.spec(GridLayout.UNDEFINED, 1f));
            lp.width = 0;
            int m = Ui.dp(this, 4);
            lp.setMargins(m, m, m, m);
            tile.setLayoutParams(lp);
            tile.setOnClickListener(v -> { chosenSpecialty = idx; render(); });
            grid.addView(tile);
        }
        root.addView(grid);

        boolean isOther = chosenSpecialty == Prefs.SPECIALTIES.length - 1;
        if (isOther) {
            root.addView(Ui.space(this, 8));
            String cur = Prefs.specialty(this);
            boolean known = false;
            for (int i = 0; i < Prefs.SPECIALTIES.length - 1; i++) if (Prefs.SPECIALTIES[i].equals(cur)) known = true;
            if (!known && !"أخرى".equals(cur)) other.setText(cur);
            root.addView(other);
        }

        root.addView(Ui.space(this, 8));
        root.addView(Ui.muted(this, "اسم الطبيب أو العيادة (يظهر في رسالة الترحيب):"));
        final EditText doctor = Ui.input(this, "مثال: د. أحمد علي", Prefs.setupDone(this) ? Prefs.doctor(this) : "", false);
        root.addView(doctor);

        root.addView(Ui.primary(this, "التالي ←", v -> {
            if (chosenSpecialty < 0) { toast("اختر نوع الطبيب أولاً"); return; }
            String spec = Prefs.SPECIALTIES[chosenSpecialty];
            if (chosenSpecialty == Prefs.SPECIALTIES.length - 1) {
                spec = other.getText().toString().trim();
                if (spec.isEmpty()) { toast("اكتب الاختصاص"); return; }
            }
            String d = doctor.getText().toString().trim();
            if (d.isEmpty()) d = "الدكتور";
            Prefs.sp(this).edit().putString("specialty", spec).putString("doctor", d).apply();
            step = 2;
            render();
        }));
    }

    private void renderApps(LinearLayout root) {
        root.addView(Ui.title(this, "اربط التطبيق مع:"));
        root.addView(Ui.muted(this, "سيقرأ التطبيق الرسائل الواردة ويرد تلقائياً على الواتساب الذي تختاره."));
        root.addView(Ui.space(this, 8));

        String[] names = {"واتساب العادي", "واتساب الأعمال (Business)", "الاثنين معاً"};
        String[] icons = {"💬", "💼", "🔗"};
        for (int i = 0; i < names.length; i++) {
            final int idx = i;
            LinearLayout row = Ui.hbox(this);
            int p = Ui.dp(this, 16);
            row.setPadding(p, p, p, p);
            boolean sel = i == chosenApp;
            row.setBackground(Ui.round(this, sel ? Ui.PRIMARY_LIGHT : Color.WHITE, 14,
                    sel ? Ui.PRIMARY : Color.parseColor("#E2E8F0")));
            TextView ic = Ui.text(this, icons[i], 26, Ui.TEXT, false);
            ic.setPadding(0, 0, 0, 0);
            TextView nm = Ui.text(this, "   " + names[i], 16, Ui.TEXT, true);
            row.addView(ic);
            row.addView(nm);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
            lp.bottomMargin = Ui.dp(this, 10);
            row.setLayoutParams(lp);
            row.setOnClickListener(v -> { chosenApp = idx; render(); });
            root.addView(row);
        }

        root.addView(Ui.primary(this, "حفظ والبدء ✓", v -> {
            if (chosenApp < 0) { toast("اختر نوع الواتساب"); return; }
            Prefs.sp(this).edit()
                    .putBoolean("use_wa", chosenApp == 0 || chosenApp == 2)
                    .putBoolean("use_w4b", chosenApp == 1 || chosenApp == 2)
                    .putBoolean("setup_done", true)
                    .apply();
            startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP));
            finish();
        }));
        root.addView(Ui.outline(this, "→ رجوع", v -> { step = 1; render(); }));
    }

    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }
}
