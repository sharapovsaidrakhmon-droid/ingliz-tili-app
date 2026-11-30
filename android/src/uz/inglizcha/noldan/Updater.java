package uz.inglizcha.noldan;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Content updater for the offline course.
 *
 * The feed is a folder of static files with a manifest.txt:
 *   version 3
 *   apk 2 https://.../app.apk
 *   f <sha256> <size> <path>
 *
 * A newer version is assembled in files/www_new (unchanged files are copied from the current bundle,
 * changed or new ones are downloaded), every file is checked against its sha-256, and only then is the
 * folder swapped in as files/www. On any error the current version stays untouched.
 * Several feed addresses (mirrors) can be given; they are tried in order until one answers.
 * Plain Java on purpose: no Android classes, so it can be tested on a desktop JVM.
 */
public final class Updater {

    /** Where the current bundle's files are read from (the APK assets or files/www). */
    public interface Source {
        InputStream open(String path) throws IOException;
    }

    public static final class Manifest {
        public int version;
        public int apkCode;
        public String apkUrl = "";
        public String text = "";
        public final Map<String, String[]> files = new LinkedHashMap<>();

        public static Manifest parse(String text) throws IOException {
            Manifest m = new Manifest();
            m.text = text;
            for (String raw : text.split("\n")) {
                String line = raw.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split(" ");
                if (p[0].equals("version") && p.length == 2) {
                    m.version = Integer.parseInt(p[1]);
                } else if (p[0].equals("apk") && p.length >= 2) {
                    m.apkCode = Integer.parseInt(p[1]);
                    m.apkUrl = p.length > 2 && p[2].startsWith("https://") ? p[2] : "";
                } else if (p[0].equals("f")) {
                    if (p.length != 4 || !safePath(p[3]) || !p[1].matches("[0-9a-f]{64}") || !p[2].matches("[0-9]{1,9}"))
                        throw new IOException("bad manifest line");
                    m.files.put(p[3], new String[]{p[1], p[2]});
                }
            }
            if (m.version <= 0 || !m.files.containsKey("index.html")) throw new IOException("bad manifest");
            return m;
        }
    }

    public static final class Result {
        /** 1 = new version installed, 0 = already up to date, -1 = failed (nothing changed). */
        public int state;
        public int version;
        public int apkCode;
        public String apkUrl = "";
        public int downloaded;
        public boolean offline;
        public String error = "";
    }

    static boolean safePath(String p) {
        return !p.startsWith("/") && !p.contains("..") && p.matches("[A-Za-z0-9._/-]{1,120}");
    }

    private final String[] bases;
    private final File root;
    private final int timeoutMs;
    private String base;

    public Updater(String[] bases, File root, int timeoutMs) {
        this.bases = new String[bases.length];
        for (int i = 0; i < bases.length; i++) this.bases[i] = bases[i].endsWith("/") ? bases[i] : bases[i] + "/";
        this.root = root;
        this.timeoutMs = timeoutMs;
    }

    public File liveDir() {
        return new File(root, "www");
    }

    /** Finish a swap that was interrupted (e.g. the app was killed between the two renames). */
    public void recover() {
        File live = liveDir(), old = new File(root, "www_old");
        if (!live.exists() && old.exists()) old.renameTo(live);
        deleteTree(new File(root, "www_new"));
        if (live.exists()) deleteTree(old);
    }

    /** The manifest of the downloaded bundle, or null if there is none or it is incomplete. */
    public Manifest liveManifest() {
        try {
            File dir = liveDir();
            Manifest m = Manifest.parse(new String(readAll(new FileInputStream(new File(dir, "manifest.txt"))), "UTF-8"));
            if (!new File(dir, "index.html").isFile()) return null;
            return m;
        } catch (Exception e) {
            return null;
        }
    }

    /** Try each mirror in turn; the first that gives an answer (up to date or installed) wins. */
    public Result run(Manifest current, Source currentFiles) {
        Result last = null;
        boolean allOffline = true;
        for (String b : bases) {
            base = b;
            Result r = runOnce(current, currentFiles);
            if (r.state >= 0) return r;
            allOffline &= r.offline;
            last = r;
        }
        if (last != null) last.offline = allOffline;
        return last;
    }

    private Result runOnce(Manifest current, Source currentFiles) {
        Result r = new Result();
        File stage = new File(root, "www_new");
        try {
            String text = new String(fetch("manifest.txt?t=" + (System.currentTimeMillis() / 60000), 1 << 20), "UTF-8");
            Manifest remote = Manifest.parse(text);
            r.version = remote.version;
            r.apkCode = remote.apkCode;
            r.apkUrl = remote.apkUrl;
            if (remote.version <= current.version) {
                r.state = 0;
                return r;
            }
            deleteTree(stage);
            if (!stage.mkdirs()) throw new IOException("cannot create staging folder");
            for (Map.Entry<String, String[]> e : remote.files.entrySet()) {
                String path = e.getKey(), sha = e.getValue()[0];
                long size = Long.parseLong(e.getValue()[1]);
                File out = new File(stage, path);
                File parent = out.getParentFile();
                if (parent != null && !parent.isDirectory() && !parent.mkdirs()) throw new IOException("mkdir " + path);
                String[] have = current.files.get(path);
                boolean ok = false;
                if (have != null && have[0].equals(sha)) {
                    try (InputStream in = currentFiles.open(path); OutputStream o = new FileOutputStream(out)) {
                        copy(in, o);
                    } catch (IOException ignored) {
                    }
                    ok = out.isFile() && out.length() == size && sha256(out).equals(sha);
                }
                if (!ok) {
                    byte[] data = fetch(path + "?h=" + sha.substring(0, 12), size + 1);
                    if (data.length != size || !sha256(data).equals(sha)) throw new IOException("checksum mismatch: " + path);
                    try (OutputStream o = new FileOutputStream(out)) {
                        o.write(data);
                    }
                    r.downloaded++;
                }
            }
            try (OutputStream o = new FileOutputStream(new File(stage, "manifest.txt"))) {
                o.write(text.getBytes("UTF-8"));
            }
            File live = liveDir(), old = new File(root, "www_old");
            deleteTree(old);
            if (live.exists() && !live.renameTo(old)) throw new IOException("cannot move current version");
            if (!stage.renameTo(live)) {
                old.renameTo(live);
                throw new IOException("cannot install new version");
            }
            deleteTree(old);
            r.state = 1;
            return r;
        } catch (Exception ex) {
            deleteTree(stage);
            r.state = -1;
            r.offline = ex instanceof java.net.UnknownHostException || ex instanceof java.net.ConnectException
                    || ex instanceof java.net.SocketTimeoutException || ex instanceof java.net.NoRouteToHostException;
            r.error = ex.getClass().getSimpleName() + ": " + ex.getMessage();
            return r;
        }
    }

    private byte[] fetch(String path, long maxBytes) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(base + path).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setUseCaches(false);
        c.setRequestProperty("Cache-Control", "no-cache");
        try {
            int code = c.getResponseCode();
            if (code != 200) throw new IOException("HTTP " + code + " for " + path);
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream bo = new ByteArrayOutputStream();
                byte[] buf = new byte[16384];
                int n;
                long total = 0;
                while ((n = in.read(buf)) > 0) {
                    total += n;
                    if (total > maxBytes) throw new IOException("too large: " + path);
                    bo.write(buf, 0, n);
                }
                return bo.toByteArray();
            }
        } finally {
            c.disconnect();
        }
    }

    static byte[] readAll(InputStream in) throws IOException {
        try (InputStream i = in) {
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            copy(i, bo);
            return bo.toByteArray();
        }
    }

    static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
    }

    static String sha256(byte[] data) throws IOException {
        try {
            return hex(MessageDigest.getInstance("SHA-256").digest(data));
        } catch (Exception e) {
            throw new IOException(e);
        }
    }

    static String sha256(File f) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
            return hex(md.digest());
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IOException(e);
        }
    }

    private static String hex(byte[] b) {
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    static void deleteTree(File f) {
        if (f == null || !f.exists()) return;
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteTree(k);
        f.delete();
    }
}
