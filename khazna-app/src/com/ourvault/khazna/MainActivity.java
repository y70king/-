package com.ourvault.khazna;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;

import java.net.InetAddress;
import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.Date;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int PICK_VAULT_DIR = 1, PICK_SEND_DIR = 2;

    private SharedPreferences prefs;
    private LinearLayout root;

    // vault
    private VaultServer server;
    private WifiManager.WifiLock wifiLock;
    private WifiManager.MulticastLock mcLock;
    private TextView vaultStatus, vaultLog;
    private Button vaultToggle;
    private final ArrayDeque<String> logLines = new ArrayDeque<>();

    // sender
    private Sender sender;
    private EditText codeInput, ipInput;
    private TextView sendFolderText, sendStatus, sendResult;
    private ProgressBar sendProgress;
    private Button sendButton, cancelButton, findButton;
    private Uri sendTree;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("khazna", MODE_PRIVATE);
        ScrollView sv = new ScrollView(this);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        int p = dp(18);
        root.setPadding(p, p, p, p);
        sv.addView(root);
        setContentView(sv);
        String role = prefs.getString("role", "");
        if ("vault".equals(role)) showVault();
        else if ("sender".equals(role)) showSender();
        else showHome();
    }

    @Override
    protected void onDestroy() {
        stopVault();
        if (sender != null) sender.cancel();
        super.onDestroy();
    }

    // ---------------------------------------------------------------- home

    private void showHome() {
        stopVault();
        root.removeAllViews();
        setTitle("الخزنة");
        title("أهلاً 👋");
        text("التطبيق ينقل المجلد اللي تختاره من تلفونك للتلفون الثاني، عالواي فاي مال البيت فقط، وبتشفير. ما ينقل شي إلا إذا إنت ضغطت إرسال.\n\nشنو هذا التلفون؟");
        button("📦  هذا التلفون القديم (الخزنة — يستلم ويحفظ)", v -> { prefs.edit().putString("role", "vault").apply(); showVault(); });
        button("📱  هذا تلفوني (يرسل للخزنة)", v -> { prefs.edit().putString("role", "sender").apply(); showSender(); });
    }

    private void changeRole() {
        new AlertDialog.Builder(this)
                .setMessage("تريد تغيّر نوع هذا التلفون؟")
                .setPositiveButton("إي", (d, w) -> { prefs.edit().remove("role").apply(); showHome(); })
                .setNegativeButton("لا", null).show();
    }

    // ---------------------------------------------------------------- vault

    private void showVault() {
        root.removeAllViews();
        setTitle("📦 الخزنة");
        String code = prefs.getString("code", null);
        if (code == null) {
            code = Proto.newCode();
            prefs.edit().putString("code", code).apply();
        }

        label("رمز الربط (اكتبه بتلفونك مرة وحدة):");
        TextView codeView = new TextView(this);
        codeView.setText(code);
        codeView.setTextSize(24);
        codeView.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        codeView.setTextIsSelectable(true);
        codeView.setGravity(Gravity.CENTER);
        codeView.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        codeView.setPadding(0, dp(8), 0, dp(8));
        codeView.setBackgroundColor(Color.parseColor("#EEF2F7"));
        root.addView(codeView, matchWrap());
        small("لا تنطي هذا الرمز لأي أحد. اللي ما عنده الرمز ما يكدر يرسل ولا يشوف شي.");
        button("🔄 رمز جديد (التلفونات القديمة تنفصل)", v -> new AlertDialog.Builder(this)
                .setMessage("راح تحتاج تكتب الرمز الجديد بتلفونك. متأكد؟")
                .setPositiveButton("إي", (d, w) -> {
                    stopVault();
                    prefs.edit().putString("code", Proto.newCode()).apply();
                    showVault();
                })
                .setNegativeButton("لا", null).show());

        space();
        String dir = prefs.getString("vaultDir", null);
        label("مكان الحفظ: " + (dir == null ? "ما محدد بعد" : folderLabel(Uri.parse(dir))));
        button("📁 اختار مكان الحفظ", v -> pickFolder(PICK_VAULT_DIR));

        space();
        vaultToggle = button("▶  تشغيل الاستلام", v -> { if (server == null) startVault(); else stopVault(); });
        vaultStatus = text("متوقف");
        small("خلّي التطبيق مفتوح والتلفون عالشاحن وقت النقل.");

        space();
        label("السجل:");
        vaultLog = new TextView(this);
        vaultLog.setTextSize(13);
        vaultLog.setTextIsSelectable(true);
        root.addView(vaultLog, matchWrap());
        renderLog();

        space();
        link("تغيير نوع هذا التلفون", v -> changeRole());

        if (dir != null) startVault();
    }

    private void startVault() {
        String dir = prefs.getString("vaultDir", null);
        if (dir == null) { toastDialog("اختار مكان الحفظ أول."); return; }
        String code = Proto.normalize(prefs.getString("code", ""));
        Uri tree = Uri.parse(dir);
        VaultServer s = new VaultServer(getContentResolver(), tree, Proto.keyFromCode(code), this::addLog);
        try {
            s.start();
        } catch (Exception e) {
            toastDialog("ما كدر يشغّل الاستلام: " + e.getMessage());
            return;
        }
        server = s;
        WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        if (wm != null) {
            wifiLock = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "khazna");
            wifiLock.acquire();
            mcLock = wm.createMulticastLock("khazna");
            mcLock.acquire();
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (vaultToggle != null) vaultToggle.setText("⏹  إيقاف الاستلام");
        List<String> ips = Net.localIps();
        if (vaultStatus != null) vaultStatus.setText("🟢 شغّال وينتظر" + (ips.isEmpty()
                ? " — ⚠️ مو متصل بالواي فاي"
                : "\nعنوان هذا التلفون: " + android.text.TextUtils.join("  ،  ", ips)));
        addLog("▶ بدأ الاستلام");
    }

    private void stopVault() {
        if (server == null) return;
        server.stop();
        server = null;
        if (wifiLock != null && wifiLock.isHeld()) wifiLock.release();
        if (mcLock != null && mcLock.isHeld()) mcLock.release();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (vaultToggle != null) vaultToggle.setText("▶  تشغيل الاستلام");
        if (vaultStatus != null) vaultStatus.setText("متوقف");
        addLog("⏹ توقف الاستلام");
    }

    private void addLog(String line) {
        String t = new SimpleDateFormat("HH:mm", Locale.US).format(new Date());
        runOnUiThread(() -> {
            logLines.addFirst(t + "  " + line);
            while (logLines.size() > 200) logLines.removeLast();
            renderLog();
        });
    }

    private void renderLog() {
        if (vaultLog == null) return;
        vaultLog.setText(logLines.isEmpty() ? "—" : android.text.TextUtils.join("\n", logLines));
    }

    // ---------------------------------------------------------------- sender

    private void showSender() {
        root.removeAllViews();
        setTitle("📱 إرسال للخزنة");

        label("رمز الربط (من شاشة الخزنة):");
        codeInput = new EditText(this);
        codeInput.setText(prefs.getString("senderCode", ""));
        codeInput.setHint("XXXX-XXXX-XXXX-XXXX-XXXX");
        codeInput.setTypeface(Typeface.MONOSPACE);
        codeInput.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        codeInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        root.addView(codeInput, matchWrap());
        link("👁 إظهار/إخفاء الرمز", v -> {
            boolean hidden = (codeInput.getInputType() & InputType.TYPE_TEXT_VARIATION_PASSWORD) != 0;
            codeInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
                    | (hidden ? InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD : InputType.TYPE_TEXT_VARIATION_PASSWORD));
            codeInput.setTypeface(Typeface.MONOSPACE);
        });

        space();
        label("عنوان الخزنة (يتعبّى بروحه):");
        ipInput = new EditText(this);
        ipInput.setText(prefs.getString("vaultIp", ""));
        ipInput.setHint("192.168.1.5");
        ipInput.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        ipInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        root.addView(ipInput, matchWrap());
        findButton = button("🔍 دوّر على الخزنة", v -> findVault());

        space();
        String last = prefs.getString("sendDir", null);
        if (last != null) sendTree = Uri.parse(last);
        sendFolderText = label("المجلد: " + (sendTree == null ? "ما مختار" : folderLabel(sendTree)));
        button("📁 اختار المجلد اللي تريد ترسله", v -> pickFolder(PICK_SEND_DIR));

        space();
        sendButton = button("⬆  إرسال للخزنة", v -> startSend());
        sendProgress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        sendProgress.setMax(1000);
        sendProgress.setVisibility(View.GONE);
        root.addView(sendProgress, matchWrap());
        sendStatus = text("");
        cancelButton = button("✖  إلغاء", v -> { if (sender != null) sender.cancel(); });
        cancelButton.setVisibility(View.GONE);
        sendResult = text("");

        space();
        link("تغيير نوع هذا التلفون", v -> changeRole());
    }

    private byte[] senderKey() {
        String c = Proto.normalize(codeInput.getText().toString());
        if (c == null) {
            toastDialog("رمز الربط ناقص أو غلط. انسخه مثل ما هو من شاشة الخزنة (20 حرف ورقم).");
            return null;
        }
        prefs.edit().putString("senderCode", codeInput.getText().toString().trim()).apply();
        return Proto.keyFromCode(c);
    }

    private void findVault() {
        byte[] key = senderKey();
        if (key == null) return;
        findButton.setEnabled(false);
        sendStatus.setText("يدوّر على الخزنة بالشبكة…");
        new Thread(() -> {
            InetAddress a = Net.discover(key, 4000);
            runOnUiThread(() -> {
                findButton.setEnabled(true);
                if (a != null) {
                    ipInput.setText(a.getHostAddress());
                    prefs.edit().putString("vaultIp", a.getHostAddress()).apply();
                    sendStatus.setText("✅ لكيت الخزنة");
                } else {
                    sendStatus.setText("ما لكيتها. تأكد إن الخزنة شغّالة وعلى نفس الواي فاي، أو اكتب عنوانها بإيدك (مكتوب بشاشة الخزنة).");
                }
            });
        }).start();
    }

    private void startSend() {
        byte[] key = senderKey();
        if (key == null) return;
        if (sendTree == null) { toastDialog("اختار المجلد أول."); return; }
        String ipText = ipInput.getText().toString().trim();
        prefs.edit().putString("vaultIp", ipText).apply();

        sender = new Sender();
        final Sender me = sender;
        final Uri tree = sendTree;
        setSending(true);
        sendResult.setText("");
        new Thread(() -> {
            String msg;
            try {
                InetAddress addr = null;
                if (!ipText.isEmpty()) {
                    try { addr = InetAddress.getByName(ipText); } catch (Exception ignored) {}
                }
                if (addr == null) {
                    post("يدوّر على الخزنة…");
                    addr = Net.discover(key, 4000);
                    if (addr == null) throw new Sender.UserError("ما لكيت الخزنة. تأكد إنها شغّالة وعلى نفس الواي فاي.");
                    final String found = addr.getHostAddress();
                    runOnUiThread(() -> ipInput.setText(found));
                    prefs.edit().putString("vaultIp", found).apply();
                }
                Sender.Result r = me.run(getContentResolver(), tree, addr, key, new SendUi());
                StringBuilder sb = new StringBuilder();
                if (r.failed.isEmpty()) {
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
            runOnUiThread(() -> {
                setSending(false);
                sendStatus.setText("");
                sendResult.setText(m);
            });
        }).start();
    }

    private final class SendUi implements Sender.UI {
        private long lastUi;
        @Override public void status(String s) { post(s); }
        @Override public void progress(long done, long total) {
            long now = System.currentTimeMillis();
            if (now - lastUi < 150 && done < total) return;
            lastUi = now;
            int v = (int) (done * 1000 / total);
            runOnUiThread(() -> sendProgress.setProgress(v));
        }
    }

    private void post(String s) { runOnUiThread(() -> sendStatus.setText(s)); }

    private void setSending(boolean on) {
        sendButton.setEnabled(!on);
        findButton.setEnabled(!on);
        cancelButton.setVisibility(on ? View.VISIBLE : View.GONE);
        sendProgress.setVisibility(on ? View.VISIBLE : View.GONE);
        if (on) {
            sendProgress.setProgress(0);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        } else {
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
    }

    // ---------------------------------------------------------------- folders

    private void pickFolder(int req) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try {
            startActivityForResult(i, req);
        } catch (Exception e) {
            toastDialog("هذا التلفون ما بيه مختار مجلدات.");
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK || data == null || data.getData() == null) return;
        Uri tree = data.getData();
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | (req == PICK_VAULT_DIR ? Intent.FLAG_GRANT_WRITE_URI_PERMISSION : 0);
        try { getContentResolver().takePersistableUriPermission(tree, flags); } catch (Exception ignored) {}
        if (req == PICK_VAULT_DIR) {
            stopVault();
            prefs.edit().putString("vaultDir", tree.toString()).apply();
            showVault();
        } else {
            sendTree = tree;
            prefs.edit().putString("sendDir", tree.toString()).apply();
            sendFolderText.setText("المجلد: " + folderLabel(tree));
            sendResult.setText("");
        }
    }

    private String folderLabel(Uri tree) {
        try {
            String n = Saf.displayName(getContentResolver(), Saf.docUri(tree, Saf.rootId(tree)));
            if (n != null) return n;
        } catch (Exception ignored) {}
        return tree.getLastPathSegment();
    }

    // ---------------------------------------------------------------- tiny UI kit

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    private LinearLayout.LayoutParams matchWrap() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(4);
        return lp;
    }

    private TextView title(String s) {
        TextView t = text(s);
        t.setTextSize(24);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private TextView text(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(16);
        t.setTextColor(Color.parseColor("#1F2933"));
        t.setTextDirection(View.TEXT_DIRECTION_ANY_RTL);
        root.addView(t, matchWrap());
        return t;
    }

    private TextView label(String s) {
        TextView t = text(s);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private TextView small(String s) {
        TextView t = text(s);
        t.setTextSize(13);
        t.setTextColor(Color.parseColor("#616E7C"));
        return t;
    }

    private Button button(String s, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setOnClickListener(l);
        root.addView(b, matchWrap());
        return b;
    }

    private void link(String s, View.OnClickListener l) {
        TextView t = small(s);
        t.setTextColor(Color.parseColor("#2563EB"));
        t.setPadding(0, dp(10), 0, dp(10));
        t.setOnClickListener(l);
    }

    private void space() {
        View v = new View(this);
        root.addView(v, new LinearLayout.LayoutParams(1, dp(14)));
    }

    private void toastDialog(String s) {
        new AlertDialog.Builder(this).setMessage(s).setPositiveButton("زين", null).show();
    }
}
