package com.ourvault.khazna;

import android.os.Handler;
import android.os.Looper;

import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;

/** Shared live state between the background service and the screen. */
final class Hub {
    interface Listener { void changed(); }

    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final List<Listener> listeners = new ArrayList<>();
    private static final AtomicBoolean pending = new AtomicBoolean();

    // vault
    static volatile boolean vaultOn;
    static volatile String vaultActivity = "";
    private static final ArrayDeque<String> log = new ArrayDeque<>();

    // sender
    static volatile boolean sending;
    static volatile String sendStatus = "";
    static volatile int sendPermille;
    static volatile String sendResult = "";
    static volatile String sendSpeed = "";

    private Hub() {}

    static void addListener(Listener l) { MAIN.post(() -> { if (!listeners.contains(l)) listeners.add(l); }); }

    static void removeListener(Listener l) { MAIN.post(() -> listeners.remove(l)); }

    /** Tells the screen and the notification to redraw (coalesced). */
    static void changed() {
        if (pending.compareAndSet(false, true)) {
            MAIN.postDelayed(() -> {
                pending.set(false);
                for (Listener l : new ArrayList<>(listeners)) l.changed();
            }, 100);
        }
    }

    static void log(String line) {
        String t = new SimpleDateFormat("HH:mm", Locale.US).format(new Date());
        synchronized (log) {
            log.addFirst(t + "  " + line);
            while (log.size() > 300) log.removeLast();
        }
        changed();
    }

    static String logText() {
        synchronized (log) {
            return log.isEmpty() ? "—" : android.text.TextUtils.join("\n", log);
        }
    }

    /** Measures transfer speed over the last few seconds. */
    static final class Rate {
        private long windowStart = System.currentTimeMillis(), windowBytes;
        private String text = "";

        synchronized void add(long n) {
            windowBytes += n;
            long now = System.currentTimeMillis();
            if (now - windowStart >= 1000) {
                double mbps = windowBytes / 1048576.0 / ((now - windowStart) / 1000.0);
                text = String.format(Locale.US, "%.1f MB/s", mbps);
                windowStart = now;
                windowBytes = 0;
            }
        }

        synchronized String text() { return text; }
    }
}
