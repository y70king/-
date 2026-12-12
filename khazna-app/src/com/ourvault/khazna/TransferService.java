package com.ourvault.khazna;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import java.net.InetAddress;

/**
 * Keeps the vault listening and transfers running after the app is closed:
 * a foreground service with a notification, a CPU wake lock and a Wi-Fi lock.
 */
public class TransferService extends Service implements Hub.Listener {
    static final String VAULT_ON = "vault_on", VAULT_OFF = "vault_off", SEND = "send", CANCEL = "cancel";
    static final String X_TREE = "tree", X_IP = "ip", X_CODE = "code";
    private static final int NOTE_ID = 1, DONE_ID = 2;
    private static final String CHANNEL = "transfer", CHANNEL_DONE = "done";

    private SharedPreferences prefs;
    private NotificationManager nm;
    private VaultServer vault;
    private volatile Sender sender;
    private PowerManager.WakeLock wake;
    private WifiManager.WifiLock wifi, wifiFast;
    private WifiManager.MulticastLock multicast;

    static void command(Context c, String action, Intent extras) {
        Intent i = new Intent(c, TransferService.class).setAction(action);
        if (extras != null) i.putExtras(extras);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i);
        else c.startService(i);
    }

    @Override
    public void onCreate() {
        super.onCreate();
        prefs = getSharedPreferences("khazna", MODE_PRIVATE);
        nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(CHANNEL, "النقل", NotificationManager.IMPORTANCE_LOW));
            nm.createNotificationChannel(new NotificationChannel(CHANNEL_DONE, "انتهاء النقل", NotificationManager.IMPORTANCE_DEFAULT));
        }
        Hub.addListener(this);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        goForeground();
        String action = intent == null ? null : intent.getAction();
        if (action == null) {
            // restarted by the system after being killed: bring the vault back if it was on
            if (prefs.getBoolean("vaultOn", false)) startVault();
        } else if (VAULT_ON.equals(action)) {
            startVault();
        } else if (VAULT_OFF.equals(action)) {
            prefs.edit().putBoolean("vaultOn", false).apply();
            stopVault();
        } else if (SEND.equals(action)) {
            startSend(intent);
        } else if (CANCEL.equals(action)) {
            Sender s = sender;
            if (s != null) s.cancel();
        }
        updateLocks();
        stopIfIdle();
        return START_STICKY;
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public void onDestroy() {
        Hub.removeListener(this);
        stopVault();
        Sender s = sender;
        if (s != null) s.cancel();
        releaseLocks();
        super.onDestroy();
    }

    // ------------------------------------------------------------ vault

    private void startVault() {
        if (vault != null) return;
        String dir = prefs.getString("vaultDir", null);
        String code = Proto.normalize(prefs.getString("code", ""));
        if (dir == null || code == null) return;
        VaultServer v = new VaultServer(getContentResolver(), Uri.parse(dir), Proto.keyFromCode(code), this::scanIntoGallery);
        try {
            v.start();
        } catch (Exception e) {
            Hub.log("⚠️ ما كدر يشغّل الاستلام: " + e.getMessage());
            return;
        }
        vault = v;
        prefs.edit().putBoolean("vaultOn", true).apply();
        Hub.vaultOn = true;
        Hub.log("▶ بدأ الاستلام");
    }

    private void stopVault() {
        if (vault == null) return;
        vault.stop();
        vault = null;
        Hub.vaultOn = false;
        Hub.vaultActivity = "";
        Hub.log("⏹ توقف الاستلام");
    }

    /**
     * Files land in an ordinary folder the user picked, so they belong to the phone, not
     * to this app: they stay if the app is removed or updated. This only asks the phone
     * to index each new file at once so it appears in the gallery without a restart.
     */
    private void scanIntoGallery(Uri doc) {
        String id = android.provider.DocumentsContract.getDocumentId(doc); // e.g. "primary:Pictures/Vault/a.jpg"
        int colon = id.indexOf(':');
        if (colon < 0) return;
        String volume = id.substring(0, colon), rel = id.substring(colon + 1);
        String base = "primary".equalsIgnoreCase(volume)
                ? android.os.Environment.getExternalStorageDirectory().getPath()
                : "/storage/" + volume;
        android.media.MediaScannerConnection.scanFile(this, new String[] {base + "/" + rel}, null, null);
    }

    // ------------------------------------------------------------ sending

    private void startSend(Intent intent) {
        if (sender != null) return;
        String treeStr = intent.getStringExtra(X_TREE);
        String code = Proto.normalize(intent.getStringExtra(X_CODE));
        String ipText = intent.getStringExtra(X_IP);
        if (treeStr == null || code == null) return;
        final byte[] key = Proto.keyFromCode(code);
        final Uri tree = Uri.parse(treeStr);
        final Sender me = new Sender();
        sender = me;
        Hub.sending = true;
        Hub.sendResult = "";
        Hub.sendStatus = "يبدأ…";
        Hub.sendPermille = 0;
        Hub.sendSpeed = "";
        Hub.changed();

        new Thread(() -> {
            String msg;
            boolean good = false;
            try {
                InetAddress addr = null;
                if (ipText != null && !ipText.isEmpty()) {
                    try { addr = InetAddress.getByName(ipText); } catch (Exception ignored) {}
                }
                if (addr == null) {
                    Hub.sendStatus = "يدوّر على الخزنة…";
                    Hub.changed();
                    addr = Net.discover(key, 4000);
                    if (addr == null) throw new Sender.UserError("ما لكيت الخزنة. تأكد إنها شغّالة وعلى نفس الواي فاي.");
                    prefs.edit().putString("vaultIp", addr.getHostAddress()).apply();
                }
                Sender.Result r;
                try {
                    r = me.run(getContentResolver(), tree, addr, key, ui);
                } catch (Sender.UserError e) {
                    // the vault may have a new address: look for it once and retry
                    if (e.getMessage() != null && e.getMessage().startsWith("انقطع") && ipText != null && !ipText.isEmpty()) {
                        Hub.sendStatus = "يدوّر على الخزنة…";
                        Hub.changed();
                        InetAddress found = Net.discover(key, 4000);
                        if (found == null || found.equals(addr)) throw e;
                        prefs.edit().putString("vaultIp", found.getHostAddress()).apply();
                        r = me.run(getContentResolver(), tree, found, key, ui);
                    } else {
                        throw e;
                    }
                }
                StringBuilder sb = new StringBuilder();
                if (r.failed.isEmpty()) {
                    good = true;
                    sb.append("✅ تم! كل الملفات (").append(r.total).append(") صارت بالخزنة وتم التحقق منها.\n");
                    sb.append("وصل جديد: ").append(r.sent).append("   موجود من قبل: ").append(r.skipped).append("\n\n");
                    sb.append("تكدر هسه تمسح هذا المجلد من تلفونك، والنسخة تبقى بالخزنة.");
                } else {
                    sb.append("⚠️ وصل ").append(r.sent + r.skipped).append(" من ").append(r.total)
                            .append(". هذني ما وصلن — لا تمسحهن، وأعد الإرسال:\n");
                    for (int i = 0; i < r.failed.size() && i < 30; i++) sb.append("• ").append(r.failed.get(i)).append('\n');
                }
                msg = sb.toString();
            } catch (Sender.UserError e) {
                msg = "❌ " + e.getMessage();
            } catch (Exception e) {
                msg = "❌ صار خطأ: " + e.getMessage();
            }
            final String m = msg;
            final boolean ok = good;
            Hub.sendResult = m;
            Hub.sendStatus = "";
            Hub.sending = false;
            sender = null;
            Hub.changed();
            notifyDone(ok ? "✅ خلص النقل للخزنة" : "النقل ما كمل", m);
            new android.os.Handler(getMainLooper()).post(() -> { updateLocks(); stopIfIdle(); });
        }, "khazna-send").start();
    }

    private final Sender.UI ui = new SenderUi();

    private static final class SenderUi implements Sender.UI {
        @Override public void status(String s) { Hub.sendStatus = s; Hub.changed(); }
        @Override public void progress(long done, long total, String speed) {
            Hub.sendPermille = (int) (done * 1000 / total);
            Hub.sendSpeed = speed;
            Hub.changed();
        }
    }

    // ------------------------------------------------------------ plumbing

    private void stopIfIdle() {
        if (vault == null && sender == null) {
            releaseLocks();
            if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE);
            else stopForeground(true);
            stopSelf();
        }
    }

    private void updateLocks() {
        if (vault == null && sender == null) { releaseLocks(); return; }
        if (wake == null) {
            PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
            wake = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "khazna:transfer");
            wake.setReferenceCounted(false);
        }
        if (!wake.isHeld()) wake.acquire();
        WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        if (wm == null) return;
        if (wifi == null) {
            wifi = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "khazna");
            wifi.setReferenceCounted(false);
        }
        if (!wifi.isHeld()) wifi.acquire();
        if (Build.VERSION.SDK_INT >= 29 && wifiFast == null) {
            wifiFast = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_LOW_LATENCY, "khazna-fast");
            wifiFast.setReferenceCounted(false);
        }
        if (wifiFast != null && !wifiFast.isHeld()) wifiFast.acquire();
        if (vault != null) {
            if (multicast == null) {
                multicast = wm.createMulticastLock("khazna");
                multicast.setReferenceCounted(false);
            }
            if (!multicast.isHeld()) multicast.acquire();
        } else if (multicast != null && multicast.isHeld()) {
            multicast.release();
        }
    }

    private void releaseLocks() {
        if (wake != null && wake.isHeld()) wake.release();
        if (wifi != null && wifi.isHeld()) wifi.release();
        if (wifiFast != null && wifiFast.isHeld()) wifiFast.release();
        if (multicast != null && multicast.isHeld()) multicast.release();
    }

    private PendingIntent openApp() {
        Intent i = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(this, 0, i, piFlags());
    }

    private static int piFlags() {
        return PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0);
    }

    private Notification.Builder builder(String channel) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, channel) : new Notification.Builder(this);
        return b.setSmallIcon(R.drawable.ic_stat).setContentIntent(openApp()).setShowWhen(false);
    }

    private Notification buildOngoing() {
        Notification.Builder b = builder(CHANNEL).setOngoing(true).setOnlyAlertOnce(true);
        if (sender != null || Hub.sending) {
            String speed = Hub.sendSpeed.isEmpty() ? "" : " — " + Hub.sendSpeed;
            b.setContentTitle("يرسل للخزنة " + (Hub.sendPermille / 10) + "%" + speed)
                    .setContentText(Hub.sendStatus)
                    .setProgress(1000, Hub.sendPermille, Hub.sendPermille == 0);
            Intent cancel = new Intent(this, TransferService.class).setAction(CANCEL);
            PendingIntent pi = Build.VERSION.SDK_INT >= 26
                    ? PendingIntent.getForegroundService(this, 1, cancel, piFlags())
                    : PendingIntent.getService(this, 1, cancel, piFlags());
            b.addAction(new Notification.Action.Builder(0, "إلغاء", pi).build());
        } else {
            b.setContentTitle("📦 الخزنة شغّالة")
                    .setContentText(Hub.vaultActivity.isEmpty() ? "تنتظر ملفات من تلفونك" : Hub.vaultActivity);
        }
        return b.build();
    }

    private void goForeground() {
        Notification n = buildOngoing();
        if (Build.VERSION.SDK_INT >= 29) startForeground(NOTE_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        else startForeground(NOTE_ID, n);
    }

    @Override
    public void changed() {
        if (vault != null || sender != null) nm.notify(NOTE_ID, buildOngoing());
    }

    private void notifyDone(String title, String text) {
        Notification n = builder(CHANNEL_DONE).setContentTitle(title).setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true).build();
        nm.notify(DONE_ID, n);
    }
}
