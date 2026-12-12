package com.hajozati.app;

import static org.junit.Assert.*;

import android.content.Context;

import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.util.HashMap;
import java.util.List;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 34)
public class BookingStoreTest {
    private Context c;
    private static final String D = "2026-12-12";

    @Before
    public void setUp() {
        c = RuntimeEnvironment.getApplication();
        Prefs.sp(c).edit().clear().commit();
    }

    private String names() {
        StringBuilder sb = new StringBuilder();
        for (JSONObject o : BookingStore.forDate(c, D)) sb.append(o.optInt("number")).append(o.optString("name")).append(' ');
        return sb.toString().trim();
    }

    private long idOf(String name) {
        for (JSONObject o : BookingStore.all(c)) if (name.equals(o.optString("name"))) return o.optLong("id");
        throw new AssertionError(name);
    }

    @Test
    public void queueOperations() {
        for (String n : new String[]{"A", "B", "C"}) BookingStore.addFull(c, n, "", "يدوي", new HashMap<>(), D);
        assertEquals("1A 2B 3C", names());
        assertTrue(BookingStore.move(c, idOf("C"), -1));
        assertEquals("1A 2C 3B", names());
        assertFalse(BookingStore.move(c, idOf("A"), -1));
        assertTrue(BookingStore.move(c, idOf("A"), 1));
        assertEquals("1C 2A 3B", names());
        BookingStore.delete(c, idOf("C"));
        assertEquals("1A 2B", names());
        BookingStore.setDone(c, idOf("A"), true);
        assertTrue(BookingStore.forDate(c, D).get(0).optBoolean("done"));
        HashMap<String, String> ans = new HashMap<>();
        ans.put("العمر", "9");
        BookingStore.update(c, idOf("B"), "Bee", "0770", ans, D);
        assertEquals("1A 2Bee", names());
        assertEquals("9", BookingStore.answers(BookingStore.forDate(c, D).get(1)).get("العمر"));
        // moving to another day puts it at the end there and renumbers both days
        BookingStore.addFull(c, "X", "", "يدوي", new HashMap<>(), "2026-12-13");
        BookingStore.update(c, idOf("A"), "A", "", new HashMap<>(), "2026-12-13");
        assertEquals("1Bee", names());
        List<JSONObject> next = BookingStore.forDate(c, "2026-12-13");
        assertEquals("A", next.get(1).optString("name"));
        assertEquals(2, next.get(1).optInt("number"));
    }

    @Test
    public void backupRoundTrip() throws Exception {
        Prefs.sp(c).edit().putString("doctor", "د. علي").putBoolean("setup_done", true).commit();
        BookingStore.addFull(c, "A", "", "يدوي", new HashMap<>(), D);
        BookingStore.addFull(c, "B", "", "يدوي", new HashMap<>(), D);
        String file = BookingStore.export(c).toString(1);

        // another device
        Prefs.sp(c).edit().clear().commit();
        BookingStore.addFull(c, "Local", "", "يدوي", new HashMap<>(), D);
        JSONObject backup = BookingStore.parse(file);
        assertNotNull(backup);
        assertEquals(2, BookingStore.importBookings(c, backup, false));
        assertEquals(3, BookingStore.forDate(c, D).size());
        // importing again does not duplicate
        BookingStore.importBookings(c, BookingStore.parse(file), false);
        assertEquals(3, BookingStore.forDate(c, D).size());
        BookingStore.importBookings(c, BookingStore.parse(file), true);
        assertEquals("1A 2B", names());
        BookingStore.importSettings(c, backup);
        assertEquals("د. علي", Prefs.doctor(c));
        assertTrue(Prefs.setupDone(c));
        assertNull(BookingStore.parse("hello"));
        assertNull(BookingStore.parse("{\"a\":1}"));
    }
}
