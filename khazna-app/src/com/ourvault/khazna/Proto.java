package com.ourvault.khazna;

import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.Socket;
import java.nio.charset.Charset;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * Wire protocol shared by the sender and the vault.
 *
 * Both phones hold the same pairing code (100 random bits shown on the vault).
 * A connection starts with a mutual challenge-response proving both sides know
 * the code without revealing it; then every frame is sealed with AES-256-GCM
 * using per-connection keys and a per-direction counter as the nonce, so frames
 * cannot be read, altered, replayed or reordered.
 */
final class Proto {
    static final int TCP_PORT = 47810;
    static final int UDP_PORT = 47811;
    static final int CHUNK = 256 * 1024;
    static final int MAX_FRAME = CHUNK + 1024;
    static final Charset UTF8 = Charset.forName("UTF-8");

    static final byte[] MAGIC = "KHZN1".getBytes(UTF8);
    static final byte[] DISC_ASK = "KHZ?".getBytes(UTF8);
    static final byte[] DISC_ANS = "KHZ!".getBytes(UTF8);

    // Message types
    static final byte BEGIN = 'B', BEGIN_OK = 'b', FILE = 'F', GO = 'G', SKIP = 'S',
            DATA = 'D', END = 'E', OK = 'K', BAD = 'X', FINISH = 'Z', FINISH_OK = 'z', ERR = 'e';

    private static final String ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // 32 symbols, no 0/O/1/I
    private static final int CODE_LEN = 20; // 20 * 5 bits = 100 bits
    static final SecureRandom RNG = new SecureRandom();

    private Proto() {}

    static String newCode() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < CODE_LEN; i++) {
            if (i > 0 && i % 4 == 0) sb.append('-');
            sb.append(ALPHABET.charAt(RNG.nextInt(ALPHABET.length())));
        }
        return sb.toString();
    }

    /** Returns the normalized code, or null if it is not a valid code. */
    static String normalize(String s) {
        if (s == null) return null;
        StringBuilder sb = new StringBuilder();
        for (char c : s.toUpperCase().toCharArray()) {
            if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) sb.append(c);
        }
        if (sb.length() != CODE_LEN) return null;
        for (int i = 0; i < sb.length(); i++) if (ALPHABET.indexOf(sb.charAt(i)) < 0) return null;
        return sb.toString();
    }

    static byte[] keyFromCode(String normalized) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(("khazna-pair-v1:" + normalized).getBytes(UTF8));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    static byte[] hmac(byte[] key, Object... parts) {
        try {
            Mac m = Mac.getInstance("HmacSHA256");
            m.init(new SecretKeySpec(key, "HmacSHA256"));
            for (Object p : parts) m.update(p instanceof String ? ((String) p).getBytes(UTF8) : (byte[]) p);
            return m.doFinal();
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    static byte[] random(int n) {
        byte[] b = new byte[n];
        RNG.nextBytes(b);
        return b;
    }

    static final class AuthException extends IOException {
        AuthException() { super("auth failed"); }
    }

    /** Encrypted, authenticated, ordered message channel. */
    static final class Channel {
        private final DataInputStream in;
        private final DataOutputStream out;
        private final SecretKeySpec sendKey, recvKey;
        private final byte sendDir, recvDir;
        private long sendCtr, recvCtr;

        Channel(DataInputStream in, DataOutputStream out, byte[] sk, byte sd, byte[] rk, byte rd) {
            this.in = in; this.out = out;
            this.sendKey = new SecretKeySpec(sk, "AES"); this.sendDir = sd;
            this.recvKey = new SecretKeySpec(rk, "AES"); this.recvDir = rd;
        }

        private static byte[] nonce(byte dir, long ctr) {
            byte[] n = new byte[12];
            n[0] = dir;
            for (int i = 0; i < 8; i++) n[11 - i] = (byte) (ctr >>> (8 * i));
            return n;
        }

        void send(byte[] buf, int off, int len) throws IOException {
            try {
                Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
                c.init(Cipher.ENCRYPT_MODE, sendKey, new GCMParameterSpec(128, nonce(sendDir, sendCtr++)));
                byte[] ct = c.doFinal(buf, off, len);
                out.writeInt(ct.length);
                out.write(ct);
                out.flush();
            } catch (GeneralSecurityException e) {
                throw new IOException(e);
            }
        }

        void send(byte[] msg) throws IOException { send(msg, 0, msg.length); }

        byte[] recv() throws IOException {
            int len = in.readInt();
            if (len < 16 || len > MAX_FRAME) throw new IOException("bad frame");
            byte[] ct = new byte[len];
            in.readFully(ct);
            try {
                Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
                c.init(Cipher.DECRYPT_MODE, recvKey, new GCMParameterSpec(128, nonce(recvDir, recvCtr++)));
                byte[] pt = c.doFinal(ct);
                if (pt.length == 0) throw new IOException("empty frame");
                return pt;
            } catch (GeneralSecurityException e) {
                throw new IOException("frame rejected");
            }
        }
    }

    private static void expectMagic(DataInputStream in) throws IOException {
        byte[] m = new byte[MAGIC.length];
        in.readFully(m);
        if (!Arrays.equals(m, MAGIC)) throw new IOException("not a khazna peer");
    }

    static Channel clientHandshake(Socket s, byte[] key) throws IOException {
        DataInputStream in = new DataInputStream(new java.io.BufferedInputStream(s.getInputStream(), 64 * 1024));
        DataOutputStream out = new DataOutputStream(new java.io.BufferedOutputStream(s.getOutputStream(), 64 * 1024));
        byte[] nc = random(32);
        out.write(MAGIC); out.write(nc); out.flush();
        expectMagic(in);
        byte[] ns = new byte[32]; in.readFully(ns);
        byte[] mac = new byte[32]; in.readFully(mac);
        if (!MessageDigest.isEqual(mac, hmac(key, "srv", nc, ns))) throw new AuthException();
        out.write(hmac(key, "cli", nc, ns)); out.flush();
        return new Channel(in, out, hmac(key, "c2s", nc, ns), (byte) 1, hmac(key, "s2c", nc, ns), (byte) 2);
    }

    static Channel serverHandshake(Socket s, byte[] key) throws IOException {
        DataInputStream in = new DataInputStream(new java.io.BufferedInputStream(s.getInputStream(), 64 * 1024));
        DataOutputStream out = new DataOutputStream(new java.io.BufferedOutputStream(s.getOutputStream(), 64 * 1024));
        expectMagic(in);
        byte[] nc = new byte[32]; in.readFully(nc);
        byte[] ns = random(32);
        out.write(MAGIC); out.write(ns); out.write(hmac(key, "srv", nc, ns)); out.flush();
        byte[] mac = new byte[32]; in.readFully(mac);
        if (!MessageDigest.isEqual(mac, hmac(key, "cli", nc, ns))) throw new AuthException();
        return new Channel(in, out, hmac(key, "s2c", nc, ns), (byte) 2, hmac(key, "c2s", nc, ns), (byte) 1);
    }

    // ---- small message helpers ----

    static final class W {
        final ByteArrayOutputStream bos = new ByteArrayOutputStream();
        final DataOutputStream d = new DataOutputStream(bos);
        W(byte type) { try { d.writeByte(type); } catch (IOException ignored) {} }
        W str(String s) { try { d.writeUTF(s); } catch (IOException e) { throw new IllegalStateException(e); } return this; }
        W lng(long v) { try { d.writeLong(v); } catch (IOException ignored) {} return this; }
        W bytes(byte[] b) { try { d.writeShort(b.length); d.write(b); } catch (IOException ignored) {} return this; }
        byte[] done() { return bos.toByteArray(); }
    }

    static final class R {
        final DataInputStream d;
        final byte type;
        R(byte[] msg) throws IOException {
            d = new DataInputStream(new java.io.ByteArrayInputStream(msg));
            type = d.readByte();
        }
        String str() throws IOException { return d.readUTF(); }
        long lng() throws IOException { return d.readLong(); }
        byte[] bytes() throws IOException { byte[] b = new byte[d.readUnsignedShort()]; d.readFully(b); return b; }
    }

    static byte[] msg(byte type) { return new byte[] {type}; }

    /** Splits and checks a relative path; returns null if it is unsafe. */
    static String[] safePath(String p) {
        if (p == null || p.isEmpty() || p.length() > 4096) return null;
        String[] parts = p.split("/", -1);
        if (parts.length > 32) return null;
        for (String s : parts) if (!safeName(s)) return null;
        return parts;
    }

    static boolean safeName(String s) {
        if (s == null || s.isEmpty() || s.length() > 255) return false;
        if (s.equals(".") || s.equals("..")) return false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '/' || c == '\\' || c < 32) return false;
        }
        return true;
    }

    static String hex(byte[] b) {
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format("%02x", x));
        return sb.toString();
    }
}
