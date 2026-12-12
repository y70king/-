package com.ourvault.khazna;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.Settings;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;

import java.net.InetAddress;
import java.util.List;

public class MainActivity extends Activity implements Hub.Listener {
    private static final int PICK_VAULT_DIR = 1, PICK_SEND_DIR = 2;

    private SharedPreferences prefs;
    private LinearLayout root;
    private String screen = "";

    // vault
    private TextView vaultStatus, vaultLog;
    private Button vaultToggle;

    // sender
    private EditText codeInput, ipInput;
    private TextView sendFolderText, sendStatus, sendResult;
    private ProgressBar sendProgress;
    private Button sendButton, cancelButton, findButton;
    private Uri sendTree;

    // shared
    private Button batteryButton;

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
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 5);
        }
        String role = prefs.getString("role", "");
        if ("vault".equals(role)) showVault();
        else if ("sender".equals(role)) showSender();
        else showHome();
    }

    @Override
    protected void onResume() {
        super.onResume();
        Hub.addListener(this);
        changed();
    }

    @Override
    protected void onPause() {
        Hub.removeListener(this);
        super.onPause();
    }

    /** Redraws live state from the background service. */
    @Override
    public void changed() {
        if ("vault".equals(screen)) {
            vaultToggle.setText(Hub.vaultOn ? "⏹  إيقاف الاستلام" : "▶  تشغيل الاستلام");
            if (Hub.vaultOn) {
                List<String> ips = Net.localIps();
                vaultStatus.setText("🟢 شغّال — يبقى يستلم حتى لو طلعت من التطبيق"
                        + (ips.isEmpty() ? "\n⚠️ مو متصل بالواي فاي" : "\nعنوان هذا التلفون: " + android.text.TextUtils.join("  ،  ", ips))
                        + (Hub.vaultActivity.isEmpty() ? "" : "\n" + Hub.vaultActivity));
            } else {
                vaultStatus.setText("متوقف");
            }
            vaultLog.setText(Hub.logText());
        } else if ("sender".equals(screen)) {
            boolean on = Hub.sending;
            sendButton.setEnabled(!on);
            findButton.setEnabled(!on);
            cancelButton.setVisibility(on ? View.VISIBLE : View.GONE);
            sendProgress.setVisibility(on ? View.VISIBLE : View.GONE);
            sendProgress.setProgress(Hub.sendPermille);
            String speed = Hub.sendSpeed.isEmpty() ? "" : "   ⚡ " + Hub.sendSpeed;
            sendStatus.setText(on ? (Hub.sendPermille / 10) + "%" + speed + "\n" + Hub.sendStatus
                    + "\n(تكدر تطلع من التطبيق، يبقى يرسل)" : "");
            sendResult.setText(Hub.sendResult);
            String ip = prefs.getString("vaultIp", "");
            if (!on && !ip.isEmpty() && ipInput.getText().toString().trim().isEmpty()) ipInput.setText(ip);
        }
        if (batteryButton != null) batteryButton.setVisibility(batteryRestricted() ? View.VISIBLE : View.GONE);
    }

    // ---------------------------------------------------------------- home

    private void showHome() {
        screen = "home";
        root.removeAllViews();
        setTitle("الخزنة");
        title("أهلاً 👋");
        text("التطبيق ينقل المجلد اللي تختاره من تلفونك للتلفون الثاني، عالواي فاي مال البيت فقط، وبتشفير. ما ينقل شي إلا إذا إنت ضغطت إرسال.\n\nشنو هذا التلفون؟");
        button("📦  هذا التلفون القديم (الخزنة — يستلم ويحفظ)", v -> { prefs.edit().putString("role", "vault").apply(); showVault(); changed(); });
        button("📱  هذا تلفوني (يرسل للخزنة)", v -> { prefs.edit().putString("role", "sender").apply(); showSender(); changed(); });
    }

    private void changeRole() {
        new AlertDialog.Builder(this)
                .setMessage("تريد تغيّر نوع هذا التلفون؟")
                .setPositiveButton("إي", (d, w) -> {
                    TransferService.command(this, TransferService.VAULT_OFF, null);
                    prefs.edit().remove("role").apply();
                    showHome();
                })
                .setNegativeButton("لا", null).show();
    }

    private boolean batteryRestricted() {
        if (Build.VERSION.SDK_INT < 23) return false;
        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        return pm != null && !pm.isIgnoringBatteryOptimizations(getPackageName());
    }

    private void addBatteryButton() {
        batteryButton = button("🔋 اسمح للتطبيق يشتغل بالخلفية (مهم)", v -> {
            try {
                Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName()));
                startActivity(i);
            } catch (Exception e) {
                try { startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)); } catch (Exception ignored) {}
            }
        });
    }

    // ---------------------------------------------------------------- vault

    private void showVault() {
        screen = "vault";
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
                    boolean wasOn = Hub.vaultOn;
                    TransferService.command(this, TransferService.VAULT_OFF, null);
                    prefs.edit().putString("code", Proto.newCode()).apply();
                    showVault();
                    if (wasOn) TransferService.command(this, TransferService.VAULT_ON, null);
                    changed();
                })
                .setNegativeButton("لا", null).show());

        space();
        String dir = prefs.getString("vaultDir", null);
        label("مكان الحفظ: " + (dir == null ? "ما محدد بعد" : folderLabel(Uri.parse(dir))));
        button("📁 اختار مكان الحفظ", v -> pickFolder(PICK_VAULT_DIR));
        small("الأفضل تسوي مجلد جديد داخل Pictures أو DCIM (مثلاً «الخزنة») وتختاره. الملفات تنحفظ بذاكرة التلفون نفسها وتطلع بالاستوديو، وتبقى حتى لو انمسح التطبيق أو تحدّث.");

        space();
        vaultToggle = button("▶  تشغيل الاستلام", v -> {
            if (Hub.vaultOn) {
                TransferService.command(this, TransferService.VAULT_OFF, null);
            } else if (prefs.getString("vaultDir", null) == null) {
                toastDialog("اختار مكان الحفظ أول.");
            } else {
                TransferService.command(this, TransferService.VAULT_ON, null);
            }
        });
        vaultStatus = text("متوقف");
        addBatteryButton();
        small("خلّي التلفون عالشاحن وقريب من الراوتر. إذا انطفى التلفون ورجع اشتغل، الاستلام يرجع يشتغل بروحه.");

        space();
        label("السجل:");
        vaultLog = new TextView(this);
        vaultLog.setTextSize(13);
        vaultLog.setTextIsSelectable(true);
        root.addView(vaultLog, matchWrap());

        space();
        link("تغيير نوع هذا التلفون", v -> changeRole());

        if (dir != null && !Hub.vaultOn && prefs.getBoolean("vaultOn", true)) TransferService.command(this, TransferService.VAULT_ON, null);
    }

    // ---------------------------------------------------------------- sender

    private void showSender() {
        screen = "sender";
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
            boolean hidden = (codeInput.getInputType() & InputType.TYPE_TEXT_VARIATION_PASSWORD) == InputType.TYPE_TEXT_VARIATION_PASSWORD;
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
        cancelButton = button("✖  إلغاء", v -> TransferService.command(this, TransferService.CANCEL, null));
        cancelButton.setVisibility(View.GONE);
        sendResult = text("");
        addBatteryButton();

        space();
        link("تغيير نوع هذا التلفون", v -> changeRole());
    }

    private String senderCode() {
        String raw = codeInput.getText().toString().trim();
        if (Proto.normalize(raw) == null) {
            toastDialog("رمز الربط ناقص أو غلط. انسخه مثل ما هو من شاشة الخزنة (20 حرف ورقم).");
            return null;
        }
        prefs.edit().putString("senderCode", raw).apply();
        return raw;
    }

    private void findVault() {
        String code = senderCode();
        if (code == null) return;
        byte[] key = Proto.keyFromCode(Proto.normalize(code));
        findButton.setEnabled(false);
        sendResult.setText("يدوّر على الخزنة بالشبكة…");
        new Thread(() -> {
            InetAddress a = Net.discover(key, 4000);
            runOnUiThread(() -> {
                findButton.setEnabled(!Hub.sending);
                if (a != null) {
                    ipInput.setText(a.getHostAddress());
                    prefs.edit().putString("vaultIp", a.getHostAddress()).apply();
                    sendResult.setText("✅ لكيت الخزنة");
                } else {
                    sendResult.setText("ما لكيتها. تأكد إن الخزنة شغّالة وعلى نفس الواي فاي، أو اكتب عنوانها بإيدك (مكتوب بشاشة الخزنة).");
                }
            });
        }).start();
    }

    private void startSend() {
        String code = senderCode();
        if (code == null) return;
        if (sendTree == null) { toastDialog("اختار المجلد أول."); return; }
        String ip = ipInput.getText().toString().trim();
        prefs.edit().putString("vaultIp", ip).apply();
        Intent x = new Intent();
        x.putExtra(TransferService.X_TREE, sendTree.toString());
        x.putExtra(TransferService.X_IP, ip);
        x.putExtra(TransferService.X_CODE, code);
        Hub.sending = true;
        Hub.sendResult = "";
        Hub.sendPermille = 0;
        Hub.sendStatus = "يبدأ…";
        changed();
        TransferService.command(this, TransferService.SEND, x);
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
            boolean wasOn = Hub.vaultOn;
            if (wasOn) TransferService.command(this, TransferService.VAULT_OFF, null);
            prefs.edit().putString("vaultDir", tree.toString()).apply();
            showVault();
            if (wasOn) TransferService.command(this, TransferService.VAULT_ON, null);
            changed();
        } else {
            sendTree = tree;
            prefs.edit().putString("sendDir", tree.toString()).apply();
            sendFolderText.setText("المجلد: " + folderLabel(tree));
            Hub.sendResult = "";
            changed();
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
