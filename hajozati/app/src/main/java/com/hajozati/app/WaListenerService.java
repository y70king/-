package com.hajozati.app;

import android.app.Notification;
import android.app.PendingIntent;
import android.app.RemoteInput;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Parcelable;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * Reads incoming WhatsApp / WhatsApp Business message notifications and answers them
 * through the notification's own "Reply" action.
 */
public class WaListenerService extends NotificationListenerService {

    private static final long MAX_AGE_MS = 10 * 60 * 1000L;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Set<String> seen = new HashSet<>();
    private final ArrayDeque<String> seenOrder = new ArrayDeque<>();
    /** Last reply we sent per conversation, so our own message echoed in the notification is ignored. */
    private final Map<String, String> lastReply = new HashMap<>();

    @Override
    public void onListenerConnected() {
        Prefs.log(this, "✅ الخدمة متصلة وتستمع للرسائل");
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        try {
            process(sbn);
        } catch (Throwable t) {
            Prefs.log(this, "⚠️ خطأ: " + t.getClass().getSimpleName() + " " + t.getMessage());
        }
    }

    private void process(StatusBarNotification sbn) {
        if (!Prefs.enabled(this)) return;
        String pkg = sbn.getPackageName();
        boolean wanted = (Prefs.PKG_WA.equals(pkg) && Prefs.useWa(this))
                || (Prefs.PKG_W4B.equals(pkg) && Prefs.useW4b(this));
        if (!wanted) return;

        Notification n = sbn.getNotification();
        if ((n.flags & Notification.FLAG_GROUP_SUMMARY) != 0) return;
        Bundle ex = n.extras;
        if (ex == null) return;

        Notification.Action reply = findReplyAction(n);
        if (reply == null) return;

        boolean isGroup = ex.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE) != null;
        if (Build.VERSION.SDK_INT >= 28) {
            isGroup = isGroup || ex.getBoolean(Notification.EXTRA_IS_GROUP_CONVERSATION, false);
        }
        if (isGroup && !Prefs.replyGroups(this)) return;

        CharSequence titleCs = ex.getCharSequence(Notification.EXTRA_TITLE);
        String contact = titleCs == null ? "" : titleCs.toString();
        CharSequence textCs = ex.getCharSequence(Notification.EXTRA_TEXT);
        String text = textCs == null ? null : textCs.toString();
        long time = sbn.getPostTime();
        boolean fromMe = false;

        Parcelable[] msgs = ex.getParcelableArray(Notification.EXTRA_MESSAGES);
        if (msgs != null && msgs.length > 0 && msgs[msgs.length - 1] instanceof Bundle) {
            Bundle last = (Bundle) msgs[msgs.length - 1];
            CharSequence t = last.getCharSequence("text");
            if (t != null) text = t.toString();
            time = last.getLong("time", time);
            CharSequence sender = last.getCharSequence("sender");
            Object person = last.get("sender_person");
            fromMe = sender == null && person == null;
            if (!isGroup && sender != null && sender.length() > 0) contact = sender.toString();
        }
        if (text == null || text.trim().isEmpty()) return;
        contact = contact.replaceAll("\\s*\\(\\d+[^)]*\\)\\s*$", "").trim();

        String chatId = null;
        if (Build.VERSION.SDK_INT >= 29) chatId = n.getShortcutId();
        if (chatId == null || chatId.isEmpty()) chatId = contact;
        if (chatId.isEmpty()) return;
        String key = pkg + "|" + chatId;

        // Ignore old messages that WhatsApp re-posts, duplicates, and our own reply.
        if (System.currentTimeMillis() - time > MAX_AGE_MS) return;
        String msgId = key + "|" + time + "|" + text.hashCode();
        if (!remember(msgId)) return;
        String mine = lastReply.get(key);
        if (mine != null && mine.trim().equals(text.trim())) return;
        if (fromMe && mine != null) return;

        Prefs.log(this, "📩 " + contact + " (" + Prefs.appName(pkg) + "): " + shorten(text));

        final String answer = BotEngine.handle(this, key, contact, pkg, text, true);
        if (answer == null) return;
        lastReply.put(key, answer);

        final Notification.Action action = reply;
        final String who = contact;
        handler.postDelayed(() -> {
            if (send(action, answer)) {
                Prefs.log(WaListenerService.this, "↩️ تم الرد على " + who);
            } else {
                Prefs.log(WaListenerService.this, "⚠️ تعذر إرسال الرد إلى " + who);
            }
        }, 1200);
    }

    private boolean remember(String id) {
        if (seen.contains(id)) return false;
        seen.add(id);
        seenOrder.addLast(id);
        while (seenOrder.size() > 500) seen.remove(seenOrder.removeFirst());
        return true;
    }

    private static Notification.Action findReplyAction(Notification n) {
        Notification.Action best = pick(n.actions);
        if (best != null) return best;
        Notification.WearableExtender we = new Notification.WearableExtender(n);
        return pick(we.getActions().toArray(new Notification.Action[0]));
    }

    private static Notification.Action pick(Notification.Action[] actions) {
        if (actions == null) return null;
        for (Notification.Action a : actions) {
            if (a == null || a.actionIntent == null) continue;
            RemoteInput[] ri = a.getRemoteInputs();
            if (ri == null) continue;
            for (RemoteInput r : ri) {
                if (r.getAllowFreeFormInput()) return a;
            }
        }
        return null;
    }

    private boolean send(Notification.Action action, String message) {
        try {
            RemoteInput[] inputs = action.getRemoteInputs();
            Intent intent = new Intent();
            intent.addFlags(Intent.FLAG_RECEIVER_FOREGROUND);
            Bundle results = new Bundle();
            for (RemoteInput r : inputs) results.putCharSequence(r.getResultKey(), message);
            RemoteInput.addResultsToIntent(inputs, intent, results);
            action.actionIntent.send(this, 0, intent);
            return true;
        } catch (PendingIntent.CanceledException e) {
            return false;
        } catch (Throwable t) {
            return false;
        }
    }

    private static String shorten(String s) {
        s = s.replace('\n', ' ');
        return s.length() > 60 ? s.substring(0, 60) + "…" : s;
    }
}
