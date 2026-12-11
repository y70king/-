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

import java.util.ArrayList;
import java.util.List;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 34)
public class BotEngineTest {
    private Context c;

    @Before
    public void setUp() {
        c = RuntimeEnvironment.getApplication();
        Prefs.sp(c).edit().clear().putString("doctor", "د. سارة").putString("specialty", "طبيب أسنان").commit();
    }

    private String say(String key, String text) {
        return BotEngine.handle(c, key, "أحمد", Prefs.PKG_WA, text, true);
    }

    @Test
    public void welcomeOncePerDay() {
        String r1 = say("k1", "السلام عليكم");
        assertNotNull(r1);
        assertTrue(r1.contains("د. سارة"));
        assertTrue(r1.contains("طبيب أسنان"));
        assertNull(say("k1", "هل الطبيب موجود؟"));
        // another conversation gets its own welcome
        assertNotNull(say("k2", "مرحبا"));
        // next day: simulate by moving the stored date back
        c.getSharedPreferences("conversations", Context.MODE_PRIVATE).edit()
                .putString("k1", "{\"welcomeDate\":\"2000-01-01\"}").commit();
        assertNotNull(say("k1", "مرحبا"));
    }

    @Test
    public void bookingWithName() {
        say("k", "هلو");
        String r = say("k", "حجز محمد علي");
        assertEquals("✅ تم حجز موعد باسم: محمد علي\nرقمك في الدور: 1\nفي انتظارك 🌷", r);
        assertEquals(1, BookingStore.all(c).size());
        assertEquals("محمد علي", BookingStore.all(c).get(0).optString("name"));
        // second booking gets number 2
        assertTrue(say("k", "حَجز: زينب").contains("زينب\nرقمك في الدور: 2"));
    }

    @Test
    public void firstMessageIsBookingGetsWelcomePlusConfirmation() {
        String r = say("k", "حجز علي");
        assertTrue(r.startsWith("أهلاً"));
        assertTrue(r.contains("تم حجز موعد باسم: علي"));
    }

    @Test
    public void keywordAloneAsksForName_andWordBoundary() {
        say("k", "هلو");
        assertNull(say("k", "حجزت امس"));
        assertEquals(Prefs.DEF_ASK_NAME, say("k", "حجز"));
        assertTrue(say("k", "حسين كاظم").contains("باسم: حسين كاظم"));
    }

    @Test
    public void extraQuestionsAndCancel() {
        List<Prefs.Question> qs = new ArrayList<>();
        qs.add(new Prefs.Question("العمر", "كم عمر المريض؟"));
        qs.add(new Prefs.Question("الهاتف", "رقم الهاتف؟"));
        Prefs.saveQuestions(c, qs);
        Prefs.sp(c).edit().putString("confirm", "تم {name} عمر {العمر}").commit();
        say("k", "هلو");
        assertEquals("كم عمر المريض؟", say("k", "حجز سارة"));
        assertEquals("رقم الهاتف؟", say("k", "7"));
        assertEquals("تم سارة عمر 7", say("k", "0770"));
        JSONObject a = BookingStore.all(c).get(0).optJSONObject("answers");
        assertEquals("7", a.optString("العمر"));
        assertEquals("0770", a.optString("الهاتف"));

        assertEquals("كم عمر المريض؟", say("k", "حجز ليلى"));
        assertEquals(Prefs.DEF_CANCEL_MSG, say("k", "إلغاء"));
        assertNull(say("k", "شكرا"));
        assertEquals(1, BookingStore.all(c).size());
    }

    @Test
    public void multipleKeywords() {
        Prefs.sp(c).edit().putString("keywords", "حجز، موعد").commit();
        say("k", "هلو");
        assertTrue(say("k", "موعد نور").contains("نور"));
    }

    @Test
    public void simulatorDoesNotSave() {
        BotEngine.handle(c, "s", "t", "test", "حجز علي", false);
        assertEquals(0, BookingStore.all(c).size());
    }
}
