package com.ourvault.khazna;

import android.content.ContentResolver;
import android.net.Uri;

import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;

/** Runs on the main phone: sends one chosen folder to the vault, then stops. */
final class Sender {
    interface UI {
        void status(String s);
        void progress(long done, long total);
    }

    static final class Result {
        int sent, skipped;
        final List<String> failed = new ArrayList<>();
        int total;
    }

    static final class UserError extends IOException {
        UserError(String m) { super(m); }
    }

    private volatile boolean cancelled;
    private volatile Socket socket;

    void cancel() {
        cancelled = true;
        try { Socket s = socket; if (s != null) s.close(); } catch (IOException ignored) {}
    }

    private void check() throws IOException {
        if (cancelled) throw new UserError("انلغى النقل");
    }

    Result run(ContentResolver cr, Uri tree, InetAddress addr, byte[] key, UI ui) throws IOException {
        if (!Net.isLan(addr)) throw new UserError("هذا العنوان مو من شبكة البيت، والتطبيق يرسل داخل البيت فقط");

        ui.status("يجمع قائمة الملفات…");
        String folder = Saf.displayName(cr, Saf.docUri(tree, Saf.rootId(tree)));
        if (folder == null || !Proto.safeName(folder)) folder = "مجلد";
        List<Saf.Item> items = new ArrayList<>();
        Saf.walk(cr, tree, Saf.rootId(tree), "", items);
        Result res = new Result();
        res.total = items.size();
        if (items.isEmpty()) throw new UserError("المجلد فارغ");
        long totalBytes = 0;
        for (Saf.Item it : items) totalBytes += it.size;
        final long total = Math.max(1, totalBytes * 2); // read once to fingerprint, once to send
        final long[] done = {0};
        Saf.Progress prog = n -> {
            check();
            done[0] += n;
            ui.progress(done[0], total);
        };

        ui.status("يتصل بالخزنة…");
        Socket s = new Socket();
        socket = s;
        try {
            check();
            s.connect(new InetSocketAddress(addr, Proto.TCP_PORT), 6000);
            s.setSoTimeout(120_000);
            s.setTcpNoDelay(true);
            Proto.Channel ch;
            try {
                ch = Proto.clientHandshake(s, key);
            } catch (Proto.AuthException e) {
                throw new UserError("رمز الربط غلط — تأكد إنه نفس الرمز اللي بالخزنة");
            }

            ch.send(new Proto.W(Proto.BEGIN).str(folder).done());
            Proto.R r = new Proto.R(ch.recv());
            if (r.type == Proto.ERR) throw new UserError(r.str());
            if (r.type != Proto.BEGIN_OK) throw new IOException("unexpected reply");

            byte[] buf = new byte[Proto.CHUNK + 1];
            int i = 0;
            for (Saf.Item it : items) {
                i++;
                check();
                ui.status("(" + i + "/" + items.size() + ") " + it.rel);

                // 1) fingerprint the file and learn its real size
                long size = 0;
                byte[] sha;
                try (InputStream in = cr.openInputStream(it.uri)) {
                    if (in == null) throw new IOException("cannot open");
                    MessageDigest md = MessageDigest.getInstance("SHA-256");
                    int n;
                    while ((n = in.read(buf, 0, Proto.CHUNK)) > 0) {
                        md.update(buf, 0, n);
                        size += n;
                        prog.add(n);
                    }
                    sha = md.digest();
                } catch (UserError e) {
                    throw e;
                } catch (Exception e) {
                    res.failed.add(it.rel);
                    continue;
                }

                ch.send(new Proto.W(Proto.FILE).str(it.rel).lng(size).bytes(sha).done());
                r = new Proto.R(ch.recv());
                if (r.type == Proto.SKIP) {
                    res.skipped++;
                    prog.add(size);
                    continue;
                }
                if (r.type != Proto.GO) throw new IOException("unexpected reply");

                // 2) send it; the vault checks the fingerprint before keeping it
                long sentBytes = 0;
                buf[0] = Proto.DATA;
                try (InputStream in = cr.openInputStream(it.uri)) {
                    if (in != null) {
                        while (sentBytes < size) {
                            int n = in.read(buf, 1, (int) Math.min(Proto.CHUNK, size - sentBytes));
                            if (n <= 0) break;
                            ch.send(buf, 0, n + 1);
                            sentBytes += n;
                            prog.add(n);
                        }
                    }
                }
                ch.send(Proto.msg(Proto.END));
                r = new Proto.R(ch.recv());
                if (r.type == Proto.OK) res.sent++;
                else res.failed.add(it.rel);
            }
            ch.send(Proto.msg(Proto.FINISH));
            r = new Proto.R(ch.recv());
            if (r.type != Proto.FINISH_OK) throw new IOException("unexpected reply");
            ui.progress(total, total);
            return res;
        } catch (UserError e) {
            throw e;
        } catch (IOException e) {
            if (cancelled) throw new UserError("انلغى النقل");
            throw new UserError("انقطع الاتصال بالخزنة. تأكد إن التطبيق مفتوح عليها وإنكم على نفس الواي فاي، وبعدين أعد الإرسال (الملفات اللي وصلت ما تنعاد).");
        } finally {
            socket = null;
            try { s.close(); } catch (IOException ignored) {}
        }
    }
}
