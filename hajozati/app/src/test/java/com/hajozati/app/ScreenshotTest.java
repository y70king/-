package com.hajozati.app;

import android.app.Activity;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ScrollView;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

import java.io.File;
import java.io.FileOutputStream;
import java.util.HashMap;

/** Renders screens to PNG (only when SCREENSHOT_DIR is set). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 34, qualifiers = "w400dp-h1600dp-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class ScreenshotTest {

    private void shot(Activity a, String name) throws Exception {
        String dir = System.getenv("SCREENSHOT_DIR");
        if (dir == null) return;
        View root = ((ViewGroup) a.findViewById(android.R.id.content)).getChildAt(0);
        int w = a.getResources().getDisplayMetrics().widthPixels;
        View measureTarget = root instanceof ScrollView ? ((ScrollView) root).getChildAt(0) : root;
        measureTarget.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
        int h = Math.max(measureTarget.getMeasuredHeight(), 600);
        measureTarget.layout(0, 0, w, h);
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);
        c.drawColor(Ui.BG);
        measureTarget.draw(c);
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
        HashMap<String, String> ans = new HashMap<>();
        ans.put("العمر", "34");
        BookingStore.add(ctx, "محمد علي", "أبو حسن", Prefs.PKG_WA, ans);
        BookingStore.add(ctx, "زينب كاظم", "زينب", Prefs.PKG_W4B, new HashMap<>());
        shot(Robolectric.buildActivity(MainActivity.class).setup().get(), "2_main");
        java.util.List<Prefs.Question> qs = new java.util.ArrayList<>();
        qs.add(new Prefs.Question("العمر", "كم عمر المريض؟"));
        Prefs.saveQuestions(ctx, qs);
        shot(Robolectric.buildActivity(MessagesActivity.class).setup().get(), "3_messages");
    }
}
