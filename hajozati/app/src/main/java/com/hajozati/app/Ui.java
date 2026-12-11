package com.hajozati.app;

import android.app.Activity;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Small helpers to build a consistent right-to-left UI in code. */
public final class Ui {
    public static final int PRIMARY = Color.parseColor("#0F766E");
    public static final int PRIMARY_LIGHT = Color.parseColor("#CCFBF1");
    public static final int BG = Color.parseColor("#F1F5F9");
    public static final int TEXT = Color.parseColor("#0F172A");
    public static final int MUTED = Color.parseColor("#64748B");
    public static final int DANGER = Color.parseColor("#DC2626");
    public static final int OK = Color.parseColor("#16A34A");

    private Ui() {}

    public static int dp(Context c, float v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, c.getResources().getDisplayMetrics());
    }

    public static GradientDrawable round(Context c, int color, int radiusDp, int strokeColor) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(c, radiusDp));
        if (strokeColor != 0) g.setStroke(dp(c, 1), strokeColor);
        return g;
    }

    /** Sets a scrolling RTL page as the content view and returns its vertical container. */
    public static LinearLayout page(Activity a) {
        a.getWindow().getDecorView().setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        ScrollView sv = new ScrollView(a);
        sv.setBackgroundColor(BG);
        sv.setFillViewport(true);
        LinearLayout root = vbox(a);
        int p = dp(a, 14);
        root.setPadding(p, p, p, p * 3);
        sv.addView(root);
        a.setContentView(sv);
        return root;
    }

    public static LinearLayout vbox(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        return l;
    }

    public static LinearLayout hbox(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.HORIZONTAL);
        l.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }

    public static LinearLayout card(Context c) {
        LinearLayout l = vbox(c);
        l.setBackground(round(c, Color.WHITE, 14, Color.parseColor("#E2E8F0")));
        int p = dp(c, 14);
        l.setPadding(p, p, p, p);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(c, 12);
        l.setLayoutParams(lp);
        return l;
    }

    public static TextView text(Context c, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTextDirection(View.TEXT_DIRECTION_RTL);
        t.setGravity(Gravity.START);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setLineSpacing(0, 1.15f);
        return t;
    }

    public static TextView title(Context c, String s) {
        TextView t = text(c, s, 18, TEXT, true);
        t.setPadding(0, 0, 0, dp(c, 8));
        return t;
    }

    public static TextView body(Context c, String s) { return text(c, s, 15, TEXT, false); }

    public static TextView muted(Context c, String s) { return text(c, s, 13, MUTED, false); }

    public static Button button(Context c, String s, int bg, int fg, View.OnClickListener l) {
        Button b = new Button(c);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setTextColor(fg);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(round(c, bg, 12, bg == Color.WHITE ? PRIMARY : 0));
        b.setStateListAnimator(null);
        b.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 50));
        lp.topMargin = dp(c, 8);
        b.setLayoutParams(lp);
        return b;
    }

    public static Button primary(Context c, String s, View.OnClickListener l) {
        return button(c, s, PRIMARY, Color.WHITE, l);
    }

    public static Button outline(Context c, String s, View.OnClickListener l) {
        return button(c, s, Color.WHITE, PRIMARY, l);
    }

    public static EditText input(Context c, String hint, String value, boolean multiLine) {
        EditText e = new EditText(c);
        e.setHint(hint);
        e.setText(value);
        e.setTextSize(15);
        e.setTextColor(TEXT);
        e.setTextDirection(View.TEXT_DIRECTION_RTL);
        e.setGravity(Gravity.START | Gravity.TOP);
        e.setBackground(round(c, Color.parseColor("#F8FAFC"), 10, Color.parseColor("#CBD5E1")));
        int p = dp(c, 10);
        e.setPadding(p, p, p, p);
        if (multiLine) {
            e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE
                    | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
            e.setMinLines(3);
        } else {
            e.setSingleLine(true);
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(c, 4);
        lp.bottomMargin = dp(c, 10);
        e.setLayoutParams(lp);
        return e;
    }

    public static View space(Context c, int dpH) {
        View v = new View(c);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, dp(c, dpH)));
        return v;
    }
}
