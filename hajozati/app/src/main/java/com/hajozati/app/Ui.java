package com.hajozati.app;

import android.app.Activity;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.StateListDrawable;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;
import android.view.animation.OvershootInterpolator;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.List;

/** The app's 3D design system: raised slabs, push-down keys, touch tilt and entrance motion. */
public final class Ui {
    // Calm deep-teal palette with soft mint and a touch of gold.
    public static final int BG_TOP = 0xFF0F2C33;
    public static final int BG = 0xFF0C222A;
    public static final int BG_BOTTOM = 0xFF09181F;
    public static final int SURFACE = 0xFF15323A;
    public static final int SURFACE_HI = 0xFF1F454D;
    public static final int STROKE = 0x24FFFFFF;
    public static final int TEXT = 0xFFEAF4F1;
    public static final int MUTED = 0xFF93B3AE;
    public static final int PRIMARY = 0xFF5FC9B0;
    public static final int PRIMARY_DARK = 0xFF2A7F6E;
    public static final int PRIMARY_LIGHT = 0xFF9BE8D5;
    public static final int GOLD = 0xFFD9BC86;
    public static final int GOLD_DARK = 0xFF8E7444;
    public static final int DANGER = 0xFFE58B8B;
    public static final int OK = 0xFF86D9A8;

    public enum Style { PRIMARY, SECONDARY, DANGER, GOLD }

    private static final int SCROLL_ID = 0x0A11CE;

    private Ui() {}

    public static int dp(Context c, float v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, c.getResources().getDisplayMetrics());
    }

    public static GradientDrawable round(Context c, int color, float radiusDp, int strokeColor) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(c, radiusDp));
        if (strokeColor != 0) g.setStroke(Math.max(1, dp(c, 1)), strokeColor);
        return g;
    }

    public static GradientDrawable grad(Context c, int top, int bottom, float r, int stroke) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{top, bottom});
        g.setCornerRadius(dp(c, r));
        if (stroke != 0) g.setStroke(Math.max(1, dp(c, 1)), stroke);
        return g;
    }

    private static GradientDrawable gloss(Context c, float r, int alphaTop) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{alphaTop, 0x00FFFFFF, 0x00FFFFFF});
        g.setCornerRadius(dp(c, r));
        return g;
    }

    /** A raised 3D slab: two soft shadows, a gradient face and a glossy top light. */
    public static Drawable slab(Context c, int top, int bottom, float r, int depthDp, int stroke) {
        int d = dp(c, depthDp);
        int one = dp(c, 1);
        LayerDrawable ld = new LayerDrawable(new Drawable[]{
                round(c, 0x22000000, r + 2, 0),
                round(c, 0x55000000, r, 0),
                grad(c, top, bottom, r, stroke),
                gloss(c, r, 0x1CFFFFFF)});
        ld.setLayerInset(0, 0, d + one * 2, 0, 0);
        ld.setLayerInset(1, one * 2, d, one * 2, 0);
        ld.setLayerInset(2, 0, 0, 0, d);
        ld.setLayerInset(3, one, one, one, d + one);
        return ld;
    }

    /** A 3D key that physically presses down when touched. */
    public static Drawable key(Context c, int top, int bottom, int side, float r, int depthDp) {
        int d = dp(c, depthDp);
        StateListDrawable s = new StateListDrawable();
        s.addState(new int[]{android.R.attr.state_pressed}, keyLayer(c, top, bottom, side, r, d, true));
        s.addState(new int[]{}, keyLayer(c, top, bottom, side, r, d, false));
        s.setExitFadeDuration(150);
        return s;
    }

    private static Drawable keyLayer(Context c, int top, int bottom, int side, float r, int d, boolean pressed) {
        int sx = dp(c, 3);
        int push = pressed ? d * 3 / 4 : 0;
        LayerDrawable ld = new LayerDrawable(new Drawable[]{
                round(c, 0x55000000, r, 0),
                round(c, side, r, 0),
                grad(c, top, bottom, r, 0x30FFFFFF),
                gloss(c, r, pressed ? 0x14FFFFFF : 0x33FFFFFF)});
        ld.setLayerInset(0, dp(c, 1), d, dp(c, 1), 0);
        ld.setLayerInset(1, 0, d, 0, sx);
        ld.setLayerInset(2, 0, push, 0, sx + d - push);
        ld.setLayerInset(3, dp(c, 1), push + dp(c, 1), dp(c, 1), sx + d - push);
        return ld;
    }

    /** Builds a page (optional top bar with back key) and returns its scrolling content container. */
    public static LinearLayout page(final Activity a, String title) {
        a.getWindow().getDecorView().setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        View old = a.findViewById(SCROLL_ID);
        final int y = old instanceof ScrollView ? old.getScrollY() : 0;

        LinearLayout outer = vbox(a);
        outer.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{BG_TOP, BG_BOTTOM}));
        if (title != null) {
            LinearLayout bar = hbox(a);
            int p = dp(a, 12);
            bar.setPadding(p, p, p, dp(a, 4));
            TextView back = smallKey(a, "→", Style.SECONDARY, v -> a.finish());
            bar.addView(back);
            TextView t = text(a, title, 20, TEXT, true);
            t.setPadding(dp(a, 12), 0, 0, 0);
            bar.addView(t);
            outer.addView(bar);
        }
        final ScrollView sv = new ScrollView(a);
        sv.setId(SCROLL_ID);
        sv.setFillViewport(true);
        sv.setOverScrollMode(View.OVER_SCROLL_NEVER);
        sv.setVerticalScrollBarEnabled(false);
        LinearLayout root = vbox(a);
        int p = dp(a, 14);
        root.setPadding(p, dp(a, 8), p, p * 3);
        sv.addView(root);
        outer.addView(sv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        a.setContentView(outer);
        if (y > 0) sv.post(() -> sv.scrollTo(0, y));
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

    private static LinearLayout.LayoutParams fullWidth(Context c, int bottomMarginDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(c, bottomMarginDp);
        return lp;
    }

    /** Main raised card. */
    public static LinearLayout card(Context c) {
        LinearLayout l = vbox(c);
        int depth = 6;
        l.setBackground(slab(c, SURFACE_HI, SURFACE, 20, depth, STROKE));
        int p = dp(c, 16);
        l.setPadding(p, p, p, p + dp(c, depth));
        l.setLayoutParams(fullWidth(c, 12));
        l.setClickable(true);
        tilt(l, 3f);
        return l;
    }

    /** Smaller raised panel used inside cards (patients, questions...). */
    public static LinearLayout inner(Context c, boolean highlighted) {
        LinearLayout l = vbox(c);
        int depth = 4;
        l.setBackground(highlighted
                ? slab(c, 0xFF2B6A66, 0xFF1D4D4C, 16, depth, GOLD)
                : slab(c, 0xFF1A3C44, 0xFF132F36, 16, depth, STROKE));
        int p = dp(c, 12);
        l.setPadding(p, p, p, p + dp(c, depth));
        l.setLayoutParams(fullWidth(c, 10));
        l.setClickable(true);
        tilt(l, 5f);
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
        t.setShadowLayer(dp(c, 3), 0, dp(c, 1), 0x66000000);
        return t;
    }

    public static TextView body(Context c, String s) { return text(c, s, 15, TEXT, false); }

    public static TextView muted(Context c, String s) { return text(c, s, 13, MUTED, false); }

    private static int[] colors(Style s) {
        switch (s) {
            case PRIMARY: return new int[]{0xFF86DEC8, 0xFF4BB098, 0xFF22665A, 0xFF062520};
            case DANGER: return new int[]{0xFF4E2D32, 0xFF3B2226, 0xFF1C0E10, DANGER};
            case GOLD: return new int[]{0xFFEAD5A8, 0xFFC9A66A, 0xFF76603A, 0xFF2A1F0A};
            default: return new int[]{0xFF2A5760, 0xFF1C4048, 0xFF0A2126, PRIMARY_LIGHT};
        }
    }

    /** Full-width 3D push button. */
    public static TextView button(Context c, String s, Style style, View.OnClickListener l) {
        int[] k = colors(style);
        int depth = 5;
        TextView b = text(c, s, 15, k[3], true);
        b.setGravity(Gravity.CENTER);
        b.setBackground(key(c, k[0], k[1], k[2], 14, depth));
        b.setPadding(dp(c, 14), 0, dp(c, 14), dp(c, depth + 3));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 56));
        lp.topMargin = dp(c, 6);
        b.setLayoutParams(lp);
        tilt(b, 7f);
        return b;
    }

    public static TextView primary(Context c, String s, View.OnClickListener l) { return button(c, s, Style.PRIMARY, l); }

    public static TextView outline(Context c, String s, View.OnClickListener l) { return button(c, s, Style.SECONDARY, l); }

    /** Compact square-ish 3D key (icons in action rows). */
    public static TextView smallKey(Context c, String s, Style style, View.OnClickListener l) {
        TextView b = button(c, s, style, l);
        b.setTextSize(16);
        b.setPadding(dp(c, 10), 0, dp(c, 10), dp(c, 6));
        b.setLayoutParams(new LinearLayout.LayoutParams(dp(c, 46), dp(c, 46)));
        return b;
    }

    public static EditText input(Context c, String hint, String value, boolean multiLine) {
        EditText e = new EditText(c);
        e.setHint(hint);
        e.setText(value);
        e.setTextSize(15);
        e.setTextColor(TEXT);
        e.setHintTextColor(0xFF6F8E8A);
        e.setTextDirection(View.TEXT_DIRECTION_RTL);
        e.setGravity(Gravity.START | Gravity.TOP);
        // Inset (sunken) field: darker at the top like an engraved surface.
        e.setBackground(grad(c, 0xFF081A1F, 0xFF10292F, 12, 0x2EFFFFFF));
        int p = dp(c, 12);
        e.setPadding(p, p, p, p);
        if (multiLine) {
            e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE
                    | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
            e.setMinLines(3);
        } else {
            e.setSingleLine(true);
        }
        LinearLayout.LayoutParams lp = fullWidth(c, 10);
        lp.topMargin = dp(c, 4);
        e.setLayoutParams(lp);
        return e;
    }

    public static View space(Context c, int dpH) {
        View v = new View(c);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, dp(c, dpH)));
        return v;
    }

    /** 3D sphere badge (queue number). */
    public static TextView badge(Context c, String s, boolean done) {
        TextView t = text(c, s, 17, done ? 0xFF2A1F0A : 0xFF062520, true);
        t.setGravity(Gravity.CENTER);
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setGradientType(GradientDrawable.RADIAL_GRADIENT);
        g.setGradientCenter(0.35f, 0.3f);
        g.setGradientRadius(dp(c, 40));
        g.setColors(done ? new int[]{0xFFF6E7C6, 0xFFD9BC86, 0xFF8E7444}
                : new int[]{0xFFD4FFF4, 0xFF6FD0B8, 0xFF22665A});
        GradientDrawable sh = new GradientDrawable();
        sh.setShape(GradientDrawable.OVAL);
        sh.setColor(0x66000000);
        LayerDrawable ld = new LayerDrawable(new Drawable[]{sh, g});
        ld.setLayerInset(0, dp(c, 2), dp(c, 4), dp(c, 2), 0);
        ld.setLayerInset(1, 0, 0, 0, dp(c, 3));
        t.setBackground(ld);
        t.setPadding(0, 0, 0, dp(c, 3));
        t.setLayoutParams(new LinearLayout.LayoutParams(dp(c, 48), dp(c, 51)));
        return t;
    }

    /** Small statistic tile: big value over a label. */
    public static LinearLayout chip(Context c, String value, String label, int color) {
        LinearLayout l = vbox(c);
        l.setGravity(Gravity.CENTER);
        int depth = 4;
        l.setBackground(slab(c, 0xFF1C434B, 0xFF12313A, 16, depth, STROKE));
        l.setPadding(dp(c, 6), dp(c, 10), dp(c, 6), dp(c, 10 + depth));
        TextView v = text(c, value, 24, color, true);
        v.setGravity(Gravity.CENTER);
        v.setShadowLayer(dp(c, 6), 0, 0, (color & 0x00FFFFFF) | 0x66000000);
        TextView t = text(c, label, 12, MUTED, false);
        t.setGravity(Gravity.CENTER);
        l.addView(v);
        l.addView(t);
        l.setClickable(true);
        tilt(l, 8f);
        return l;
    }

    /** Lays views out in rows of {@code cols} equal columns. */
    public static LinearLayout grid(Context c, List<View> items, int cols) {
        LinearLayout box = vbox(c);
        LinearLayout row = null;
        int gap = dp(c, 5);
        for (int i = 0; i < items.size(); i++) {
            if (i % cols == 0) {
                row = hbox(c);
                row.setGravity(Gravity.TOP);
                box.addView(row, fullWidth(c, 0));
            }
            View v = items.get(i);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.setMargins(gap, gap, gap, gap);
            if (v.getLayoutParams() != null && v.getLayoutParams().height > 0) lp.height = v.getLayoutParams().height;
            row.addView(v, lp);
        }
        if (row != null) {
            for (int i = items.size() % cols; i != 0 && i < cols; i++) {
                row.addView(new View(c), new LinearLayout.LayoutParams(0, 1, 1f));
            }
        }
        return box;
    }

    /** Interactive 3D tilt toward the finger, springing back on release. */
    public static void tilt(View v, final float max) {
        v.setCameraDistance(9000 * v.getResources().getDisplayMetrics().density);
        v.setOnTouchListener((view, e) -> {
            float w = view.getWidth(), h = view.getHeight();
            if (w == 0 || h == 0) return false;
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    view.animate().scaleX(0.975f).scaleY(0.975f).setDuration(120)
                            .setInterpolator(new DecelerateInterpolator()).start();
                    // fall through
                case MotionEvent.ACTION_MOVE: {
                    float nx = Math.max(-1f, Math.min(1f, (e.getX() - w / 2) / (w / 2)));
                    float ny = Math.max(-1f, Math.min(1f, (e.getY() - h / 2) / (h / 2)));
                    view.setRotationY(-nx * max);
                    view.setRotationX(ny * max);
                    break;
                }
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    view.animate().rotationX(0).rotationY(0).scaleX(1).scaleY(1).setDuration(500)
                            .setInterpolator(new OvershootInterpolator(3f)).start();
                    break;
                default:
                    break;
            }
            return false;
        });
    }

    /** Cards fly in, unfolding from a 3D angle. */
    public static void enter(final View v, int index) {
        v.setAlpha(0f);
        v.setTranslationY(dp(v.getContext(), 50));
        v.setRotationX(28f);
        v.setCameraDistance(9000 * v.getResources().getDisplayMetrics().density);
        v.animate().alpha(1f).translationY(0).rotationX(0)
                .setStartDelay(70L * index).setDuration(650)
                .setInterpolator(new DecelerateInterpolator(2.2f)).start();
    }

    public static void enterAll(LinearLayout root) {
        for (int i = 0; i < root.getChildCount(); i++) enter(root.getChildAt(i), i);
    }
}
