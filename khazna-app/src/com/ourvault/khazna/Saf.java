package com.ourvault.khazna;

import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.webkit.MimeTypeMap;

import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Folder access through Android's folder picker (no storage permission needed). */
final class Saf {
    private Saf() {}

    static final class Entry {
        final String id, name, mime;
        final long size;
        Entry(String id, String name, String mime, long size) { this.id = id; this.name = name; this.mime = mime; this.size = size; }
        boolean isDir() { return Document.MIME_TYPE_DIR.equals(mime); }
    }

    static String rootId(Uri tree) { return DocumentsContract.getTreeDocumentId(tree); }

    static Uri docUri(Uri tree, String id) { return DocumentsContract.buildDocumentUriUsingTree(tree, id); }

    static List<Entry> children(ContentResolver cr, Uri tree, String parentId) {
        List<Entry> out = new ArrayList<>();
        Uri q = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parentId);
        String[] cols = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE, Document.COLUMN_SIZE};
        try (Cursor c = cr.query(q, cols, null, null, null)) {
            while (c != null && c.moveToNext()) {
                out.add(new Entry(c.getString(0), c.getString(1), c.getString(2), c.isNull(3) ? 0 : c.getLong(3)));
            }
        }
        return out;
    }

    static String displayName(ContentResolver cr, Uri doc) {
        try (Cursor c = cr.query(doc, new String[] {Document.COLUMN_DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) return c.getString(0);
        } catch (Exception ignored) {}
        return null;
    }

    static String mimeFor(String name) {
        int dot = name.lastIndexOf('.');
        if (dot >= 0) {
            String m = MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substring(dot + 1).toLowerCase());
            if (m != null) return m;
        }
        return "application/octet-stream";
    }

    static byte[] sha256(ContentResolver cr, Uri doc, Progress p) throws IOException {
        try (InputStream in = cr.openInputStream(doc)) {
            if (in == null) throw new IOException("cannot open");
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[Proto.CHUNK];
            int n;
            while ((n = in.read(buf)) > 0) {
                md.update(buf, 0, n);
                if (p != null) p.add(n);
            }
            return md.digest();
        } catch (java.security.GeneralSecurityException e) {
            throw new IOException(e);
        }
    }

    interface Progress { void add(long n) throws IOException; }

    /** Walks a picked folder and lists every file with its path relative to that folder. */
    static final class Item {
        final String rel; final Uri uri; final long size;
        Item(String rel, Uri uri, long size) { this.rel = rel; this.uri = uri; this.size = size; }
    }

    static void walk(ContentResolver cr, Uri tree, String dirId, String prefix, List<Item> out) {
        for (Entry e : children(cr, tree, dirId)) {
            if (e.name == null || e.name.startsWith(".")) continue; // hidden, trashed and pending files
            String rel = prefix.isEmpty() ? e.name : prefix + "/" + e.name;
            if (e.isDir()) walk(cr, tree, e.id, rel, out);
            else out.add(new Item(rel, docUri(tree, e.id), e.size));
        }
    }

    /** Remembers folder listings while the vault writes into its folder. */
    static final class DirCache {
        private final ContentResolver cr;
        private final Uri tree;
        private final Map<String, Map<String, Entry>> lists = new HashMap<>();

        DirCache(ContentResolver cr, Uri tree) { this.cr = cr; this.tree = tree; }

        Map<String, Entry> list(String dirId) {
            Map<String, Entry> m = lists.get(dirId);
            if (m == null) {
                m = new HashMap<>();
                for (Entry e : children(cr, tree, dirId)) m.put(e.name, e);
                lists.put(dirId, m);
            }
            return m;
        }

        void forget(String dirId) { lists.remove(dirId); }

        /** Finds a sub-folder without creating it; null if missing. */
        String findDir(String parentId, String name) {
            Entry e = list(parentId).get(name);
            return e != null && e.isDir() ? e.id : null;
        }

        /** Finds or creates a sub-folder and returns its id. */
        String dir(String parentId, String name) throws IOException {
            Entry e = list(parentId).get(name);
            if (e != null && e.isDir()) return e.id;
            Uri made = DocumentsContract.createDocument(cr, docUri(tree, parentId), Document.MIME_TYPE_DIR, name);
            if (made == null) throw new IOException("cannot create folder " + name);
            forget(parentId);
            return DocumentsContract.getDocumentId(made);
        }

        Uri createFile(String parentId, String name) throws IOException {
            Uri made = DocumentsContract.createDocument(cr, docUri(tree, parentId), mimeFor(name), name);
            if (made == null) throw new IOException("cannot create file " + name);
            forget(parentId);
            return made;
        }
    }
}
