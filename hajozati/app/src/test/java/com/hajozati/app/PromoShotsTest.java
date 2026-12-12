package com.hajozati.app;

import android.app.Activity;
import android.app.Dialog;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.net.Uri;
import android.provider.Settings;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowDialog;
import org.robolectric.shadows.ShadowLooper;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.concurrent.TimeUnit;

/** Real in-app screenshots for the promo video (only when PROMO_DIR is set). */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class PromoShotsTest {
    private Context ctx;
    private final String dir = System.getenv("PROMO_DIR");

    @Before
    public void setUp() {
        ctx = RuntimeEnvironment.getApplication();
        Prefs.sp(ctx).edit().clear().commit();
        ctx.getSharedPreferences("conversations", Context.MODE_PRIVATE).edit().clear().commit();
    }

    private void configured() {
        Prefs.sp(ctx).edit().putBoolean("setup_done", true).putString("doctor", "د. سارة أحمد")
                .putString("specialty", "طبيب أسنان").putBoolean("use_wa", true).putBoolean("use_w4b", true).commit();
        List<Prefs.Question> qs = new ArrayList<>();
        qs.add(new Prefs.Question("العمر", "كم عمر المريض؟"));
        Prefs.saveQuestions(ctx, qs);
        Settings.Secure.putString(ctx.getContentResolver(), "enabled_notification_listeners",
                new ComponentName(ctx, WaListenerService.class).flattenToString());
    }

    private void patients() {
        HashMap<String, String> a1 = new HashMap<>(); a1.put("العمر", "34");
        HashMap<String, String> a2 = new HashMap<>(); a2.put("العمر", "7");
        HashMap<String, String> a3 = new HashMap<>(); a3.put("العمر", "52");
        BookingStore.add(ctx, "أحمد كريم", "أبو علي", Prefs.PKG_WA, a1);
        BookingStore.add(ctx, "زينب كاظم", "أم زينب", Prefs.PKG_W4B, a2);
        BookingStore.add(ctx, "محمد علي", "أبو حسن", Prefs.PKG_WA, a3);
        BookingStore.addFull(ctx, "حسين جاسم", "07701234567", "يدوي", new HashMap<>(), Prefs.today());
        BookingStore.setDone(ctx, BookingStore.forDate(ctx, Prefs.today()).get(0).optLong("id"), true);
    }

    private static View find(View v, String text) {
        if (v instanceof TextView && !(v instanceof EditText) && ((TextView) v).getText().toString().contains(text)) return v;
        if (v instanceof ViewGroup) {
            for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) {
                View r = find(((ViewGroup) v).getChildAt(i), text);
                if (r != null) return r;
            }
        }
        return null;
    }

    private static View clickable(View v) {
        while (v != null && !v.hasOnClickListeners()) v = (View) v.getParent();
        return v;
    }

    private static void edits(View v, List<EditText> out) {
        if (v instanceof EditText) out.add((EditText) v);
        if (v instanceof ViewGroup) for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) edits(((ViewGroup) v).getChildAt(i), out);
    }

    private View content(Activity a) { return ((ViewGroup) a.findViewById(android.R.id.content)).getChildAt(0); }

    private Bitmap draw(Activity a) {
        int w = a.getResources().getDisplayMetrics().widthPixels;
        int h = a.getResources().getDisplayMetrics().heightPixels;
        View root = content(a);
        for (int pass = 0; pass < 2; pass++) {
            root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY));
            root.layout(0, 0, w, h);
            ShadowLooper.idleMainLooper(3, TimeUnit.SECONDS);
        }
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        root.draw(new Canvas(bmp));
        return bmp;
    }

    private void drawDialog(Bitmap bmp, Dialog d) {
        Canvas c = new Canvas(bmp);
        c.drawColor(0x88000000);
        View dv = d.getWindow().getDecorView();
        int w = (int) (bmp.getWidth() * 0.92);
        dv.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec((int) (bmp.getHeight() * 0.9), View.MeasureSpec.AT_MOST));
        dv.layout(0, 0, w, dv.getMeasuredHeight());
        List<EditText> es = new ArrayList<>();
        edits(dv, es);
        for (EditText x : es) { x.setSelection(x.getText().length()); x.clearFocus(); }
        ShadowLooper.idleMainLooper(1, TimeUnit.SECONDS);
        dv.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec((int) (bmp.getHeight() * 0.9), View.MeasureSpec.AT_MOST));
        dv.layout(0, 0, w, dv.getMeasuredHeight());
        c.save();
        c.translate((bmp.getWidth() - w) / 2f, (bmp.getHeight() - dv.getMeasuredHeight()) / 2f);
        dv.draw(c);
        c.restore();
    }

    private void save(Bitmap bmp, String name) throws Exception {
        try (FileOutputStream out = new FileOutputStream(new File(dir, name + ".png"))) {
            bmp.compress(Bitmap.CompressFormat.PNG, 100, out);
        }
    }

    @Test
    @Config(sdk = 34, qualifiers = "w400dp-h820dp-xhdpi")
    public void phoneScreens() throws Exception {
        if (dir == null) return;
        // Setup wizard
        Activity setup = Robolectric.buildActivity(SetupActivity.class).setup().get();
        save(draw(setup), "setup1");
        List<EditText> e = new ArrayList<>();
        edits(content(setup), e);
        e.get(e.size() - 1).setText("د. سارة أحمد");
        find(content(setup), "التالي").performClick();
        draw(setup);
        clickable(find(content(setup), "الاثنين")).performClick();
        save(draw(setup), "setup2");

        configured();
        // Simulator: a real conversation with the auto-reply engine
        Activity sim = Robolectric.buildActivity(SimulatorActivity.class).setup().get();
        String[] msgs = {"السلام عليكم، أريد موعد", "حجز محمد علي", "12"};
        for (int i = 0; i < msgs.length; i++) {
            List<EditText> in = new ArrayList<>();
            edits(sim.getWindow().getDecorView(), in);
            in.get(0).setText(msgs[i]);
            find(sim.getWindow().getDecorView(), "إرسال").performClick();
            save(draw(sim), "sim" + (i + 1));
        }

        patients();
        Activity main = Robolectric.buildActivity(MainActivity.class).setup().get();
        save(draw(main), "main_top");

        // Add-patient dialog
        find(content(main), "إضافة مريض").performClick();
        Dialog d = ShadowDialog.getLatestDialog();
        List<EditText> de = new ArrayList<>();
        edits(d.getWindow().getDecorView(), de);
        for (EditText x : de) {
            String hint = String.valueOf(x.getHint());
            if (hint.contains("محمد")) x.setText("فاطمة حسن");
            else if (hint.contains("اختياري")) x.setText("07801112233");
            else if (hint.contains("العمر")) x.setText("6");
            x.setSelection(0);
        }
        Bitmap withDialog = draw(main);
        drawDialog(withDialog, d);
        save(withDialog, "main_add");
        d.dismiss();

        // Import screen
        File f = new File(ctx.getCacheDir(), "x.hjz");
        try (FileOutputStream out = new FileOutputStream(f)) {
            out.write(BookingStore.export(ctx).toString().getBytes(StandardCharsets.UTF_8));
        }
        save(draw(Robolectric.buildActivity(ImportActivity.class, new Intent(Intent.ACTION_VIEW, Uri.fromFile(f))).setup().get()), "import");
    }

    @Test
    @Config(sdk = 34, qualifiers = "w400dp-h2600dp-xhdpi")
    public void tallScreens() throws Exception {
        if (dir == null) return;
        configured();
        patients();
        Activity main = Robolectric.buildActivity(MainActivity.class).setup().get();
        save(draw(main), "main_tall");
        // press "✓ تم" on the first waiting patient: real before/after
        find(content(main), "✓ تم").performClick();
        save(draw(main), "main_tall_after");
        save(draw(Robolectric.buildActivity(MessagesActivity.class).setup().get()), "messages_tall");
        Prefs.sp(ctx).edit().putBoolean("setup_done", false).commit();
        Prefs.sp(ctx).edit().remove("specialty").commit();
        save(draw(Robolectric.buildActivity(SetupActivity.class).setup().get()), "setup_tall");
    }
}
