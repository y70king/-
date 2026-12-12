package com.hajozati.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.net.Uri;
import android.view.View;
import android.view.ViewGroup;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowLooper;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;

/** Renders screens to PNG (only when SCREENSHOT_DIR is set). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 34, qualifiers = "w400dp-h2200dp-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class ScreenshotTest {

    private void shot(Activity a, String name) throws Exception {
        String dir = System.getenv("SCREENSHOT_DIR");
        if (dir == null) return;
        ShadowLooper.idleMainLooper(3, java.util.concurrent.TimeUnit.SECONDS);
        View root = ((ViewGroup) a.findViewById(android.R.id.content)).getChildAt(0);
        int w = a.getResources().getDisplayMetrics().widthPixels;
        int h = a.getResources().getDisplayMetrics().heightPixels;
        root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY));
        root.layout(0, 0, w, h);
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);
        a.getWindow().getDecorView().getBackground();
        root.draw(c);
        try (FileOutputStream out = new FileOutputStream(new File(dir, name + ".png"))) {
            bmp.compress(Bitmap.CompressFormat.PNG, 100, out);
        }
    }

    @Test
    public void screens() throws Exception {
        Context ctx = RuntimeEnvironment.getApplication();
        Prefs.sp(ctx).edit().clear().commit();
        shot(Robolectric.buildActivity(SetupActivity.class).setup().get(), "1_setup_specialty");

        Prefs.sp(ctx).edit().putBoolean("setup_done", true).putString("doctor", "د. سارة أحمد")
                .putString("specialty", "طبيب أسنان").putBoolean("use_wa", true).putBoolean("use_w4b", true).commit();
        List<Prefs.Question> qs = new ArrayList<>();
        qs.add(new Prefs.Question("العمر", "كم عمر المريض؟"));
        Prefs.saveQuestions(ctx, qs);
        HashMap<String, String> ans = new HashMap<>();
        ans.put("العمر", "34");
        BookingStore.add(ctx, "محمد علي", "أبو حسن", Prefs.PKG_WA, ans);
        BookingStore.add(ctx, "زينب كاظم", "زينب", Prefs.PKG_W4B, new HashMap<>());
        BookingStore.addFull(ctx, "حسين جاسم", "07701234567", "يدوي", new HashMap<>(), Prefs.today());
        BookingStore.setDone(ctx, BookingStore.forDate(ctx, Prefs.today()).get(0).optLong("id"), true);
        shot(Robolectric.buildActivity(MainActivity.class).setup().get(), "2_main");
        shot(Robolectric.buildActivity(MessagesActivity.class).setup().get(), "3_messages");

        File f = new File(ctx.getCacheDir(), "x.hjz");
        try (FileOutputStream out = new FileOutputStream(f)) {
            out.write(BookingStore.export(ctx).toString().getBytes(StandardCharsets.UTF_8));
        }
        Intent i = new Intent(Intent.ACTION_VIEW, Uri.fromFile(f));
        shot(Robolectric.buildActivity(ImportActivity.class, i).setup().get(), "4_import");
    }
}
