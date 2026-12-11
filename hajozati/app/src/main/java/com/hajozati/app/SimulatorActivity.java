package com.hajozati.app;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.Button;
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
        setTitle("تجربة الرد");
        getWindow().getDecorView().setLayoutDirection(android.view.View.LAYOUT_DIRECTION_RTL);
        BotEngine.resetConversation(this, KEY);

        LinearLayout root = Ui.vbox(this);
        root.setBackgroundColor(Color.parseColor("#ECE5DD"));

        scroll = new ScrollView(this);
        chat = Ui.vbox(this);
        int p = Ui.dp(this, 10);
        chat.setPadding(p, p, p, p);
        scroll.addView(chat);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        bubble("هذه محاكاة لمحادثة واتساب. اكتب رسالة كأنك مريض (مثلاً: مرحبا، ثم: حجز علي حسن). الحجوزات هنا لا تُحفظ.", false, true);

        LinearLayout bar = Ui.hbox(this);
        bar.setPadding(p, p, p, p);
        bar.setBackgroundColor(Color.WHITE);
        EditText input = Ui.input(this, "اكتب رسالة…", "", false);
        LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        input.setLayoutParams(ilp);
        Button send = Ui.primary(this, "إرسال", v -> {
            String t = input.getText().toString();
            if (t.trim().isEmpty()) return;
            input.setText("");
            bubble(t, true, false);
            String r = BotEngine.handle(this, KEY, "تجربة", "test", t, false);
            if (r != null) bubble(r, false, false);
            else bubble("(لا يوجد رد — الترحيب أُرسل اليوم مسبقاً والرسالة ليست طلب حجز)", false, true);
        });
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(Ui.dp(this, 80), Ui.dp(this, 48));
        slp.setMarginStart(Ui.dp(this, 8));
        send.setLayoutParams(slp);
        bar.addView(input);
        bar.addView(send);
        root.addView(bar);

        Button newDay = Ui.outline(this, "🔄 محاكاة يوم جديد", v -> {
            BotEngine.resetConversation(this, KEY);
            bubble("— يوم جديد: ستُرسل رسالة الترحيب مرة أخرى —", false, true);
        });
        LinearLayout.LayoutParams nlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 44));
        newDay.setLayoutParams(nlp);
        root.addView(newDay);

        setContentView(root);
    }

    private void bubble(String s, boolean mine, boolean note) {
        TextView t = Ui.text(this, s, note ? 13 : 15, note ? Ui.MUTED : Ui.TEXT, false);
        int p = Ui.dp(this, 10);
        t.setPadding(p, p, p, p);
        if (!note) t.setBackground(Ui.round(this, mine ? Color.parseColor("#DCF8C6") : Color.WHITE, 12, 0));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.gravity = note ? Gravity.CENTER_HORIZONTAL : (mine ? Gravity.START : Gravity.END);
        lp.bottomMargin = Ui.dp(this, 8);
        t.setMaxWidth((int) (getResources().getDisplayMetrics().widthPixels * 0.8));
        t.setLayoutParams(lp);
        chat.addView(t);
        scroll.post(() -> scroll.fullScroll(ScrollView.FOCUS_DOWN));
    }
}
