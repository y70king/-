package com.alwan.press;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.app.Application;
import android.content.Intent;
import android.view.ViewGroup;
import android.webkit.WebView;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.lang.reflect.Method;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {26, 34})
public class MainActivityTest {
    private MainActivity activity;
    private WebView web;

    @Before
    public void launch() {
        activity = Robolectric.setupActivity(MainActivity.class);
        web = (WebView) ((ViewGroup) activity.findViewById(android.R.id.content)).getChildAt(0);
    }

    private Object bridge(String name, Object... args) throws Exception {
        Object b = shadowOf(web).getJavascriptInterface("Native");
        for (Method m : b.getClass().getDeclaredMethods()) {
            if (m.getName().equals(name)) {
                m.setAccessible(true);
                return m.invoke(b, args);
            }
        }
        throw new NoSuchMethodException(name);
    }

    @Test
    public void loadsPageAndKeepsData() throws Exception {
        assertEquals("file:///android_asset/index.html", shadowOf(web).getLastLoadedUrl());
        assertEquals("", bridge("load"));
        assertEquals(true, bridge("save", "{\"a\":\"ألوان\"}"));
        assertEquals("{\"a\":\"ألوان\"}", bridge("load"));
    }

    @Test
    public void opensTheChosenWhatsApp() throws Exception {
        for (boolean business : new boolean[]{false, true}) {
            assertEquals(true, bridge("whatsapp", business, "9647701234567", "سطر\nثاني & 100%"));
            Intent i = shadowOf(activity).getNextStartedActivity();
            assertEquals(business ? "com.whatsapp.w4b" : "com.whatsapp", i.getPackage());
            assertEquals("9647701234567", i.getData().getQueryParameter("phone"));
            assertEquals("سطر\nثاني & 100%", i.getData().getQueryParameter("text"));
        }
    }

    @Test
    public void reportsMissingWhatsApp() throws Exception {
        shadowOf((Application) RuntimeEnvironment.getApplication()).checkActivities(true);
        assertFalse((Boolean) bridge("whatsapp", true, "9647701234567", "x"));
    }

    @Test
    public void opensContactsAndBackupPickers() throws Exception {
        bridge("pickContact");
        assertEquals(Intent.ACTION_PICK, shadowOf(activity).getNextStartedActivity().getAction());
        bridge("exportFile", "a.json", "{}");
        assertEquals(Intent.ACTION_CREATE_DOCUMENT, shadowOf(activity).getNextStartedActivity().getAction());
        bridge("importFile");
        assertEquals(Intent.ACTION_OPEN_DOCUMENT, shadowOf(activity).getNextStartedActivity().getAction());
        assertTrue((Boolean) bridge("dial", "+9647701234567"));
    }
}
