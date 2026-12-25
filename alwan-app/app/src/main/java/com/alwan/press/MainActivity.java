package com.alwan.press;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.ContactsContract.CommonDataKinds.Phone;
import android.util.AtomicFile;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** Hosts the bundled page and gives it storage, WhatsApp, contacts and backup files. */
public class MainActivity extends Activity {
    private static final int PICK_CONTACT = 1, EXPORT = 2, IMPORT = 3;

    private WebView web;
    private AtomicFile store;
    private String pendingExport;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        store = new AtomicFile(new File(getFilesDir(), "alwan.json"));
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return true; // the page never navigates away
            }
        });
        web.addJavascriptInterface(new Bridge(), "Native");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.goBack ? goBack() : false", handled -> {
            if (!"true".equals(handled)) moveTaskToBack(true);
        });
    }

    private void call(String fn, String... args) {
        StringBuilder js = new StringBuilder(fn).append('(');
        for (int i = 0; i < args.length; i++) {
            if (i > 0) js.append(',');
            js.append(JSONObject.quote(args[i] == null ? "" : args[i]));
        }
        web.evaluateJavascript(js.append(')').toString(), null);
    }

    private boolean open(Intent i) {
        try {
            startActivity(i);
            return true;
        } catch (ActivityNotFoundException | SecurityException e) {
            return false;
        }
    }

    private void openForResult(Intent i, int code) {
        runOnUiThread(() -> {
            try {
                startActivityForResult(i, code);
            } catch (ActivityNotFoundException e) {
                call("toast", "لا يوجد تطبيق مناسب في هذا الهاتف");
            }
        });
    }

    private static String readAll(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        try {
            if (code == PICK_CONTACT) {
                String[] cols = {Phone.DISPLAY_NAME, Phone.NUMBER};
                try (Cursor c = getContentResolver().query(uri, cols, null, null, null)) {
                    if (c != null && c.moveToFirst()) call("onContact", c.getString(0), c.getString(1));
                }
            } else if (code == EXPORT && pendingExport != null) {
                try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                    out.write(pendingExport.getBytes(StandardCharsets.UTF_8));
                }
                pendingExport = null;
                call("toast", "تم حفظ النسخة الاحتياطية");
            } else if (code == IMPORT) {
                try (InputStream in = getContentResolver().openInputStream(uri)) {
                    call("onImport", readAll(in));
                }
            }
        } catch (Exception e) {
            call("toast", "تعذّر فتح الملف");
        }
    }

    private class Bridge {
        /** Returns "" when nothing was ever saved, and null when the saved file cannot be read. */
        @JavascriptInterface
        public String load() {
            try (InputStream in = store.openRead()) {
                return readAll(in);
            } catch (java.io.FileNotFoundException e) {
                return "";
            } catch (IOException e) {
                return null;
            }
        }

        @JavascriptInterface
        public synchronized boolean save(String json) {
            FileOutputStream out = null;
            try {
                out = store.startWrite();
                out.write(json.getBytes(StandardCharsets.UTF_8));
                store.finishWrite(out);
                return true;
            } catch (IOException e) {
                if (out != null) store.failWrite(out);
                return false;
            }
        }

        /** Opens a chat in the chosen app with the text ready; false when it is not installed. */
        @JavascriptInterface
        public boolean whatsapp(boolean business, String phone, String text) {
            String pkg = business ? "com.whatsapp.w4b" : "com.whatsapp";
            String query = "send?phone=" + Uri.encode(phone) + "&text=" + Uri.encode(text);
            for (String base : new String[]{"https://api.whatsapp.com/", "whatsapp://"}) {
                Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(base + query));
                if (open(i.setPackage(pkg))) return true;
            }
            return false;
        }

        @JavascriptInterface
        public boolean dial(String phone) {
            return open(new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", phone, null)));
        }

        @JavascriptInterface
        public void pickContact() {
            openForResult(new Intent(Intent.ACTION_PICK, Phone.CONTENT_URI), PICK_CONTACT);
        }

        @JavascriptInterface
        public void exportFile(String name, String json) {
            pendingExport = json;
            openForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("application/json").putExtra(Intent.EXTRA_TITLE, name), EXPORT);
        }

        @JavascriptInterface
        public void importFile() {
            openForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*"), IMPORT);
        }
    }
}
