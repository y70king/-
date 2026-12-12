package com.hajozati.app;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Try the auto-replies without WhatsApp. Bookings made here are not saved. */
public class SimulatorActivity extends Activity {
    private static final String KEY = "__simulator__";
    private LinearLayout chat;
    private ScrollView scroll;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        BotEngine.resetConversation(this, KEY);

        // Reuse the page frame (top bar), but replace its scroll content by a chat layout.
        LinearLayout content = Ui.page(this, "تجربة الرد");
        scroll = (ScrollView) content.getParent();
        LinearLayout outer = (LinearLayout) scroll.getParent();
        chat = content;

        bubble("هذه محاكاة لمحادثة واتساب. اكتب رسالة كأنك مريض (مثلاً: مرحبا، ثم: حجز علي حسن). الحجوزات هنا لا تُحفظ.", false, true);

        LinearLayout bar = Ui.hbox(this);
        int p = Ui.dp(this, 10);
        bar.setPadding(p, p, p, p);
        bar.setBackground(Ui.grad(this, 0xFF143238, 0xFF0C2127, 0, 0x22FFFFFF));
        EditText input = Ui.input(this, "اكتب رسالة…", "", false);
        LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        ilp.gravity = Gravity.CENTER_VERTICAL;
        bar.addView(input, ilp);
        TextView send = Ui.primary(this, "إرسال", v -> {
            String t = input.getText().toString();
            if (t.trim().isEmpty()) return;
            input.setText("");
            bubble(t, true, false);
            String r = BotEngine.handle(this, KEY, "تجربة", "test", t, false);
            if (r != null) bubble(r, false, false);
            else bubble("(لا يوجد رد — الترحيب أُرسل اليوم مسبقاً والرسالة ليست طلب حجز)", false, true);
        });
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(Ui.dp(this, 88), Ui.dp(this, 52));
        slp.setMarginStart(Ui.dp(this, 8));
        bar.addView(send, slp);
        outer.addView(bar);

        LinearLayout bottom = Ui.vbox(this);
        bottom.setPadding(p, 0, p, p);
        bottom.setBackgroundColor(0xFF0C2127);
        bottom.addView(Ui.outline(this, "🔄  محاكاة يوم جديد", v -> {
            BotEngine.resetConversation(this, KEY);
            bubble("— يوم جديد: ستُرسل رسالة الترحيب مرة أخرى —", false, true);
        }));
        outer.addView(bottom);
    }

    private void bubble(String s, boolean mine, boolean note) {
        View v;
        if (note) {
            TextView t = Ui.text(this, s, 13, Ui.MUTED, false);
            t.setGravity(Gravity.CENTER);
            v = t;
        } else {
            LinearLayout box = Ui.vbox(this);
            box.setBackground(mine
                    ? Ui.slab(this, 0xFF2C7A6B, 0xFF1F5E53, 16, 3, 0x33FFFFFF)
                    : Ui.slab(this, 0xFF24505A, 0xFF1A3F47, 16, 3, 0x22FFFFFF));
            int p = Ui.dp(this, 12);
            box.setPadding(p, p - 2, p, p + Ui.dp(this, 3));
            TextView t = Ui.text(this, s, 15, Ui.TEXT, false);
            t.setMaxWidth((int) (getResources().getDisplayMetrics().widthPixels * 0.72));
            box.addView(t);
            Ui.tilt(box, 6f);
            box.setClickable(true);
            v = box;
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.gravity = note ? Gravity.CENTER_HORIZONTAL : (mine ? Gravity.START : Gravity.END);
        lp.bottomMargin = Ui.dp(this, 8);
        chat.addView(v, lp);
        Ui.enter(v, 0);
        scroll.post(() -> scroll.fullScroll(ScrollView.FOCUS_DOWN));
    }
}
