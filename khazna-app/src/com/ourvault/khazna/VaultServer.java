package com.ourvault.khazna;

import android.content.ContentResolver;
import android.net.Uri;
import android.provider.DocumentsContract;

import java.io.IOException;
import java.io.OutputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Runs on the old phone: accepts files only from a phone that knows the pairing code. */
final class VaultServer {
    private final ContentResolver cr;
    private final Uri tree;
    private final byte[] key;
    private volatile boolean running;
    private ServerSocket server;
    private DatagramSocket udp;
    private int failures;
    private final Gallery gallery;

    /** Tells the phone's gallery about a new file so it shows up right away. */
    interface Gallery { void added(Uri doc); }

    VaultServer(ContentResolver cr, Uri tree, byte[] key, Gallery gallery) {
        this.cr = cr; this.tree = tree; this.key = key; this.gallery = gallery;
    }

    void start() throws IOException {
        server = new ServerSocket();
        server.setReuseAddress(true);
        try { server.setReceiveBufferSize(2 * 1024 * 1024); } catch (Exception ignored) {}
        server.bind(new InetSocketAddress(Proto.TCP_PORT));
        try {
            udp = new DatagramSocket(null);
            udp.setReuseAddress(true);
            udp.bind(new InetSocketAddress(Proto.UDP_PORT));
        } catch (IOException e) {
            server.close();
            throw e;
        }
        running = true;
        new Thread(this::acceptLoop, "vault-tcp").start();
        new Thread(this::discoveryLoop, "vault-udp").start();
    }

    void stop() {
        running = false;
        try { if (server != null) server.close(); } catch (IOException ignored) {}
        if (udp != null) udp.close();
    }

    private void discoveryLoop() {
        byte[] buf = new byte[64];
        int n = Proto.DISC_ASK.length;
        while (running) {
            try {
                DatagramPacket p = new DatagramPacket(buf, buf.length);
                udp.receive(p);
                if (!Net.isLan(p.getAddress()) || p.getLength() != n + 16) continue;
                byte[] d = Arrays.copyOf(p.getData(), p.getLength());
                if (!Arrays.equals(Arrays.copyOf(d, n), Proto.DISC_ASK)) continue;
                byte[] proof = Net.discoveryProof(key, Arrays.copyOfRange(d, n, n + 16));
                byte[] ans = new byte[Proto.DISC_ANS.length + 16];
                System.arraycopy(Proto.DISC_ANS, 0, ans, 0, Proto.DISC_ANS.length);
                System.arraycopy(proof, 0, ans, Proto.DISC_ANS.length, 16);
                udp.send(new DatagramPacket(ans, ans.length, p.getAddress(), p.getPort()));
            } catch (IOException e) {
                if (!running) return;
            }
        }
    }

    private void acceptLoop() {
        while (running) {
            Socket s;
            try {
                s = server.accept();
            } catch (IOException e) {
                if (!running) return;
                continue;
            }
            String who = s.getInetAddress().getHostAddress();
            try {
                if (!Net.isLan(s.getInetAddress())) {
                    Hub.log("⛔ رفض اتصال من خارج شبكة البيت: " + who);
                    continue;
                }
                s.setSoTimeout(1_800_000);
                s.setKeepAlive(true);
                Proto.tune(s);
                Proto.Channel ch;
                try {
                    ch = Proto.serverHandshake(s, key);
                } catch (Proto.AuthException e) {
                    failures++;
                    Hub.log("⛔ محاولة اتصال برمز غلط من " + who + " — انرفضت");
                    if (failures >= 5) {
                        Hub.log("⏸ محاولات غلط كثيرة، توقف الاستلام 30 ثانية");
                        Thread.sleep(30_000);
                        failures = 0;
                    }
                    continue;
                }
                failures = 0;
                session(ch);
            } catch (Exception e) {
                if (running) Hub.log("⚠️ انقطع الاتصال: " + e.getMessage());
            } finally {
                Hub.vaultActivity = "";
                Hub.changed();
                try { s.close(); } catch (IOException ignored) {}
            }
        }
    }

    private void session(Proto.Channel ch) throws IOException {
        Proto.R begin = new Proto.R(ch.recv());
        if (begin.type != Proto.BEGIN) throw new IOException("unexpected message");
        String folder = begin.str();
        if (!Proto.safeName(folder)) {
            ch.send(new Proto.W(Proto.ERR).str("اسم المجلد غير صالح").done());
            return;
        }
        Saf.DirCache dc = new Saf.DirCache(cr, tree);
        String topId = dc.dir(Saf.rootId(tree), folder);
        ch.send(Proto.msg(Proto.BEGIN_OK));
        Hub.log("📥 بدأ استلام المجلد: " + folder);
        Hub.vaultActivity = "يستلم «" + folder + "»…";
        Hub.changed();

        // 1) the list of files the sender wants to send
        List<String[]> paths = new ArrayList<>();
        List<Long> sizes = new ArrayList<>();
        while (true) {
            Proto.R m = new Proto.R(ch.recv());
            if (m.type == Proto.MANIFEST_END) break;
            if (m.type != Proto.MANIFEST) throw new IOException("unexpected message");
            int n = m.integer();
            for (int i = 0; i < n; i++) {
                String[] parts = Proto.safePath(m.str());
                long size = m.lng();
                if (parts == null || size < 0) throw new IOException("bad file entry");
                paths.add(parts);
                sizes.add(size);
                if (paths.size() > 1_000_000) throw new IOException("too many files");
            }
        }

        // 2) tell it which ones we may already have (it compares fingerprints itself)
        for (int i = 0; i < paths.size(); i++) {
            String[] parts = paths.get(i);
            String dirId = topId;
            for (int j = 0; j < parts.length - 1 && dirId != null; j++) dirId = dc.findDir(dirId, parts[j]);
            if (dirId == null) continue;
            // the file itself, or a renamed copy like "name (1).jpg" from an earlier send
            String name = parts[parts.length - 1];
            int dot = name.lastIndexOf('.');
            String base = dot > 0 ? name.substring(0, dot) : name, ext = dot > 0 ? name.substring(dot) : "";
            for (int k = 0; k <= 30; k++) {
                Saf.Entry e = dc.list(dirId).get(k == 0 ? name : base + " (" + k + ")" + ext);
                if (e == null) { if (k > 0) break; else continue; }
                if (!e.isDir() && e.size == sizes.get(i)) {
                    byte[] sha = Saf.sha256(cr, Saf.docUri(tree, e.id), null);
                    byte[] h = new Proto.W(Proto.HAVE).integer(i).bytes(sha).done();
                    ch.send(h, 0, h.length, false);
                }
            }
        }
        ch.send(Proto.msg(Proto.HAVE_END)); // flushes the HAVE list too

        // 3) receive the files, back to back
        int got = 0, bad = 0;
        Hub.Rate rate = new Hub.Rate();
        long lastUi = 0;
        while (true) {
            int len = ch.recvFrame();
            byte[] f = ch.buf();
            if (f[0] == Proto.FINISH) {
                ch.send(Proto.msg(Proto.FINISH_OK));
                Hub.log("✅ خلص «" + folder + "»: وصل " + got + " ملف" + (bad > 0 ? "، " + bad + " فشل" : ""));
                return;
            }
            if (f[0] != Proto.FILE) throw new IOException("unexpected message");
            int idx = new Proto.R(f, len).integer();
            if (idx < 0 || idx >= paths.size()) throw new IOException("bad index");
            String[] parts = paths.get(idx);
            long size = sizes.get(idx);
            String dirId = topId;
            for (int j = 0; j < parts.length - 1; j++) dirId = dc.dir(dirId, parts[j]);

            Uri out = dc.createFile(dirId, parts[parts.length - 1]);
            boolean ok = false;
            try {
                OutputStream os = cr.openOutputStream(out, "w");
                if (os == null) throw new IOException("cannot write");
                MessageDigest md;
                try { md = MessageDigest.getInstance("SHA-256"); } catch (Exception e) { throw new IOException(e); }
                long count = 0;
                byte[] sha;
                try {
                    while (true) {
                        len = ch.recvFrame();
                        f = ch.buf();
                        if (f[0] == Proto.DATA) {
                            int n = len - 1;
                            if (count + n > size) throw new IOException("too much data");
                            os.write(f, 1, n);
                            md.update(f, 1, n);
                            count += n;
                            rate.add(n);
                            long now = System.currentTimeMillis();
                            if (now - lastUi > 1000) {
                                lastUi = now;
                                Hub.vaultActivity = "يستلم «" + folder + "» — " + rate.text();
                                Hub.changed();
                            }
                        } else if (f[0] == Proto.END) {
                            sha = new Proto.R(f, len).bytes();
                            break;
                        } else {
                            throw new IOException("unexpected message");
                        }
                    }
                } finally {
                    os.close();
                }
                ok = count == size && MessageDigest.isEqual(md.digest(), sha);
                ch.send(new Proto.W(ok ? Proto.OK : Proto.BAD).integer(idx).done());
            } finally {
                if (!ok) {
                    try { DocumentsContract.deleteDocument(cr, out); } catch (Exception ignored) {}
                }
            }
            String path = android.text.TextUtils.join("/", parts);
            if (ok) {
                got++;
                Hub.log("  • " + path);
                try { gallery.added(out); } catch (Exception ignored) {}
            }
            else { bad++; Hub.log("  ✗ فشل: " + path); }
        }
    }
}
