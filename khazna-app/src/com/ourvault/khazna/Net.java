package com.ourvault.khazna;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketTimeoutException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** Local-network helpers: addresses, the LAN-only check and vault discovery. */
final class Net {
    private Net() {}

    /** True only for home-network addresses (192.168.x.x, 10.x.x.x, 172.16-31.x.x, link-local). */
    static boolean isLan(InetAddress a) {
        return a instanceof Inet4Address && (a.isSiteLocalAddress() || a.isLinkLocalAddress());
    }

    static List<String> localIps() {
        List<String> out = new ArrayList<>();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : Collections.list(ni.getInetAddresses()))
                    if (a instanceof Inet4Address && a.isSiteLocalAddress()) out.add(a.getHostAddress());
            }
        } catch (Exception ignored) {}
        return out;
    }

    private static Set<InetAddress> broadcastTargets() {
        Set<InetAddress> out = new LinkedHashSet<>();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    InetAddress a = ia.getAddress();
                    if (!(a instanceof Inet4Address) || !a.isSiteLocalAddress()) continue;
                    if (ia.getBroadcast() != null) out.add(ia.getBroadcast());
                    byte[] b = a.getAddress(); // assume a /24 as a fallback
                    b[3] = (byte) 255;
                    out.add(InetAddress.getByAddress(b));
                }
            }
            out.add(InetAddress.getByName("255.255.255.255"));
        } catch (Exception ignored) {}
        return out;
    }

    /** Proof the vault sends back: only a phone that knows the code can make it. */
    static byte[] discoveryProof(byte[] key, byte[] nonce) {
        return Arrays.copyOf(Proto.hmac(key, "disc", nonce), 16);
    }

    /** Looks for our vault on the Wi-Fi; returns its address or null. */
    static InetAddress discover(byte[] key, int timeoutMs) {
        try (DatagramSocket s = new DatagramSocket()) {
            s.setBroadcast(true);
            byte[] nonce = Proto.random(16);
            byte[] ask = new byte[Proto.DISC_ASK.length + 16];
            System.arraycopy(Proto.DISC_ASK, 0, ask, 0, Proto.DISC_ASK.length);
            System.arraycopy(nonce, 0, ask, Proto.DISC_ASK.length, 16);
            byte[] expect = discoveryProof(key, nonce);
            long deadline = System.currentTimeMillis() + timeoutMs;
            long nextSend = 0;
            byte[] buf = new byte[64];
            while (System.currentTimeMillis() < deadline) {
                if (System.currentTimeMillis() >= nextSend) {
                    for (InetAddress t : broadcastTargets()) {
                        try { s.send(new DatagramPacket(ask, ask.length, t, Proto.UDP_PORT)); } catch (Exception ignored) {}
                    }
                    nextSend = System.currentTimeMillis() + 700;
                }
                s.setSoTimeout(300);
                DatagramPacket p = new DatagramPacket(buf, buf.length);
                try { s.receive(p); } catch (SocketTimeoutException e) { continue; }
                if (!isLan(p.getAddress())) continue;
                int n = Proto.DISC_ANS.length;
                if (p.getLength() != n + 16) continue;
                byte[] d = Arrays.copyOf(p.getData(), p.getLength());
                if (!Arrays.equals(Arrays.copyOf(d, n), Proto.DISC_ANS)) continue;
                if (MessageDigest.isEqual(Arrays.copyOfRange(d, n, n + 16), expect)) return p.getAddress();
            }
        } catch (Exception ignored) {}
        return null;
    }
}
