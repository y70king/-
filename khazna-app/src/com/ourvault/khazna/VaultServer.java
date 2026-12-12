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
import java.util.Arrays;

/** Runs on the old phone: accepts files only from a phone that knows the pairing code. */
final class VaultServer {
    interface Log { void log(String line); }

    private final ContentResolver cr;
    private final Uri tree;
    private final byte[] key;
    private final Log log;
    private volatile boolean running;
    private ServerSocket server;
    private DatagramSocket udp;
    private int failures;

    VaultServer(ContentResolver cr, Uri tree, byte[] key, Log log) {
        this.cr = cr; this.tree = tree; this.key = key; this.log = log;
    }

    void start() throws IOException {
        server = new ServerSocket();
        server.setReuseAddress(true);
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
                    log.log("⛔ رفض اتصال من خارج شبكة البيت: " + who);
                    continue;
                }
                s.setSoTimeout(120_000);
                s.setTcpNoDelay(true);
                Proto.Channel ch;
                try {
                    ch = Proto.serverHandshake(s, key);
                } catch (Proto.AuthException e) {
                    failures++;
                    log.log("⛔ محاولة اتصال برمز غلط من " + who + " — انرفضت");
                    if (failures >= 5) {
                        log.log("⏸ محاولات غلط كثيرة، توقف الاستلام 30 ثانية");
                        Thread.sleep(30_000);
                        failures = 0;
                    }
                    continue;
                }
                failures = 0;
                session(ch);
            } catch (Exception e) {
                if (running) log.log("⚠️ انقطع الاتصال: " + e.getMessage());
            } finally {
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
        log.log("📥 بدأ استلام المجلد: " + folder);

        int got = 0, skipped = 0, bad = 0;
        while (true) {
            Proto.R m = new Proto.R(ch.recv());
            if (m.type == Proto.FINISH) {
                ch.send(Proto.msg(Proto.FINISH_OK));
                log.log("✅ خلص «" + folder + "»: " + got + " ملف جديد، " + skipped + " موجود من قبل"
                        + (bad > 0 ? "، " + bad + " فشل" : ""));
                return;
            }
            if (m.type != Proto.FILE) throw new IOException("unexpected message");
            String path = m.str();
            long size = m.lng();
            byte[] sha = m.bytes();
            String[] parts = Proto.safePath(path);
            if (parts == null || size < 0 || sha.length != 32) throw new IOException("bad file entry");

            String dirId = topId;
            for (int i = 0; i < parts.length - 1; i++) dirId = dc.dir(dirId, parts[i]);
            String name = parts[parts.length - 1];

            Saf.Entry existing = dc.list(dirId).get(name);
            if (existing != null && !existing.isDir() && existing.size == size
                    && MessageDigest.isEqual(Saf.sha256(cr, Saf.docUri(tree, existing.id), null), sha)) {
                ch.send(Proto.msg(Proto.SKIP));
                skipped++;
                continue;
            }

            Uri out = dc.createFile(dirId, name);
            boolean ok = false;
            try {
                OutputStream os = cr.openOutputStream(out, "w");
                if (os == null) throw new IOException("cannot write");
                ch.send(Proto.msg(Proto.GO));
                MessageDigest md;
                try { md = MessageDigest.getInstance("SHA-256"); } catch (Exception e) { throw new IOException(e); }
                long count = 0;
                try {
                    while (true) {
                        byte[] f = ch.recv();
                        if (f[0] == Proto.DATA) {
                            int n = f.length - 1;
                            if (count + n > size) throw new IOException("too much data");
                            os.write(f, 1, n);
                            md.update(f, 1, n);
                            count += n;
                        } else if (f[0] == Proto.END) {
                            break;
                        } else {
                            throw new IOException("unexpected message");
                        }
                    }
                } finally {
                    os.close();
                }
                ok = count == size && MessageDigest.isEqual(md.digest(), sha);
                ch.send(Proto.msg(ok ? Proto.OK : Proto.BAD));
            } finally {
                if (!ok) {
                    try { DocumentsContract.deleteDocument(cr, out); } catch (Exception ignored) {}
                }
            }
            if (ok) { got++; log.log("  • " + path); }
            else { bad++; log.log("  ✗ فشل: " + path); }
        }
    }
}
