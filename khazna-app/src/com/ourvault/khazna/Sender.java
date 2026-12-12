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
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Runs on the main phone: sends one chosen folder to the vault, then stops.
 * Each file is read once (fingerprinted while it is sent), and files are sent back
 * to back while a second thread collects the vault's confirmations.
 */
final class Sender {
    interface UI {
        void status(String s);
        void progress(long done, long total, String speed);
    }

    static final class Result {
        int sent, skipped, total;
        final List<String> failed = new ArrayList<>();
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
        if (items.isEmpty()) throw new UserError("المجلد فارغ");
        Result res = new Result();
        res.total = items.size();
        long totalBytes = 0;
        for (Saf.Item it : items) totalBytes += it.size;
        final long total = Math.max(1, totalBytes);
        final long[] done = {0};
        final Hub.Rate rate = new Hub.Rate();

        ui.status("يتصل بالخزنة…");
        Socket s = new Socket();
        socket = s;
        Thread reader = null;
        try {
            check();
            Proto.tune(s);
            s.connect(new InetSocketAddress(addr, Proto.TCP_PORT), 6000);
            s.setSoTimeout(300_000);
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

            // 1) send the list of files
            ui.status("يرسل قائمة الملفات (" + items.size() + ")…");
            Proto.W batch = null;
            int inBatch = 0;
            List<byte[]> batches = new ArrayList<>();
            for (Saf.Item it : items) {
                if (batch == null) batch = new Proto.W(Proto.MANIFEST);
                batch.str(it.rel).lng(it.size);
                inBatch++;
                if (batch.size() > 200_000) { batches.add(finish(batch, inBatch)); batch = null; inBatch = 0; }
            }
            if (batch != null) batches.add(finish(batch, inBatch));
            for (byte[] b : batches) ch.send(b, 0, b.length, false);
            ch.send(Proto.msg(Proto.MANIFEST_END));

            // 2) which ones might the vault already have?
            Map<Integer, List<byte[]>> have = new HashMap<>();
            while (true) {
                r = new Proto.R(ch.recv());
                if (r.type == Proto.HAVE_END) break;
                if (r.type != Proto.HAVE) throw new IOException("unexpected reply");
                int hi = r.integer();
                if (hi < 0 || hi >= items.size()) throw new IOException("bad index");
                List<byte[]> l = have.get(hi);
                if (l == null) have.put(hi, l = new ArrayList<>());
                l.add(r.bytes());
            }
            boolean[] skip = new boolean[items.size()];
            byte[] buf = new byte[Proto.CHUNK + 1];
            if (!have.isEmpty()) ui.status("يتأكد من الملفات الموجودة بالخزنة…");
            for (Map.Entry<Integer, List<byte[]>> e : have.entrySet()) {
                check();
                Saf.Item it = items.get(e.getKey());
                try {
                    byte[] mine = Saf.sha256(cr, it.uri, null);
                    for (byte[] theirs : e.getValue()) {
                        if (MessageDigest.isEqual(mine, theirs)) {
                            skip[e.getKey()] = true;
                            res.skipped++;
                            done[0] += it.size;
                            break;
                        }
                    }
                } catch (IOException ignored) {}
            }

            // 3) collect confirmations on a second thread while we keep sending
            final Object lock = new Object();
            final boolean[] finished = {false};
            final IOException[] readerError = {null};
            reader = new Thread(() -> {
                try {
                    while (true) {
                        Proto.R m = new Proto.R(ch.recv());
                        if (m.type == Proto.FINISH_OK) break;
                        int idx = m.integer();
                        synchronized (lock) {
                            if (m.type == Proto.OK) res.sent++;
                            else res.failed.add(items.get(idx).rel);
                        }
                    }
                } catch (IOException e) {
                    readerError[0] = e;
                } finally {
                    synchronized (lock) { finished[0] = true; lock.notifyAll(); }
                }
            }, "khazna-acks");
            s.setSoTimeout(0); // a big file can take many minutes before its confirmation
            s.setKeepAlive(true);
            reader.start();

            long lastUi = 0;
            int i = 0;
            for (int idx = 0; idx < items.size(); idx++) {
                i++;
                if (skip[idx]) continue;
                check();
                if (readerError[0] != null) throw readerError[0];
                Saf.Item it = items.get(idx);
                ui.status("(" + i + "/" + items.size() + ") " + it.rel);
                send(ch, new Proto.W(Proto.FILE).integer(idx).done(), false);
                MessageDigest md;
                try { md = MessageDigest.getInstance("SHA-256"); } catch (Exception e) { throw new IOException(e); }
                long sentBytes = 0;
                buf[0] = Proto.DATA;
                InputStream in = null;
                try { in = cr.openInputStream(it.uri); } catch (Exception ignored) {}
                if (in != null) {
                    try {
                        while (sentBytes < it.size) {
                            int n = in.read(buf, 1, (int) Math.min(Proto.CHUNK, it.size - sentBytes));
                            if (n <= 0) break;
                            md.update(buf, 1, n);
                            ch.send(buf, 0, n + 1, false);
                            sentBytes += n;
                            done[0] += n;
                            rate.add(n);
                            long now = System.currentTimeMillis();
                            if (now - lastUi > 300) {
                                lastUi = now;
                                ui.progress(done[0], total, rate.text());
                            }
                            check();
                        }
                    } catch (UserError e) {
                        throw e;
                    } catch (IOException e) {
                        if (cancelled || s.isClosed()) throw e;
                        // a read error on our side: the vault will reject this file
                    } finally {
                        try { in.close(); } catch (IOException ignored) {}
                    }
                }
                byte[] sha = md.digest();
                send(ch, new Proto.W(Proto.END).bytes(sha).done(), true);
            }
            ch.send(Proto.msg(Proto.FINISH));

            ui.status("ينتظر تأكيد الخزنة…");
            synchronized (lock) {
                long deadline = System.currentTimeMillis() + 300_000;
                while (!finished[0] && System.currentTimeMillis() < deadline) {
                    try { lock.wait(1000); } catch (InterruptedException e) { throw new IOException(e); }
                    check();
                }
            }
            if (readerError[0] != null) throw readerError[0];
            if (!finished[0]) throw new IOException("no confirmation");
            ui.progress(total, total, rate.text());
            return res;
        } catch (UserError e) {
            throw e;
        } catch (IOException e) {
            if (cancelled) throw new UserError("انلغى النقل");
            throw new UserError("انقطع الاتصال بالخزنة. تأكد إنها شغّالة وإنكم على نفس الواي فاي، وبعدين أعد الإرسال (الملفات اللي وصلت ما تنعاد).");
        } finally {
            socket = null;
            try { s.close(); } catch (IOException ignored) {}
            if (reader != null) try { reader.join(2000); } catch (InterruptedException ignored) {}
        }
    }

    private static void send(Proto.Channel ch, byte[] m, boolean flush) throws IOException {
        ch.send(m, 0, m.length, flush);
    }

    /** Prepends the entry count to a manifest batch. */
    private static byte[] finish(Proto.W batch, int count) {
        byte[] body = batch.done(); // type byte, then entries
        byte[] out = new byte[body.length + 4];
        out[0] = body[0];
        out[1] = (byte) (count >>> 24); out[2] = (byte) (count >>> 16); out[3] = (byte) (count >>> 8); out[4] = (byte) count;
        System.arraycopy(body, 1, out, 5, body.length - 1);
        return out;
    }
}
