package com.exvius.local;

import android.app.Activity;
import android.app.Application;
import android.app.DownloadManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONArray;
import org.json.JSONObject;

/** One complete first download, cached offline play, and static release updates. */
public final class DataUpdates {
    private static final String LATEST = "https://raw.githubusercontent.com/Elvlin/exvius-offline/main/data/latest.json";
    private static final String ASSETS = "https://github.com/Elvlin/exvius-offline/releases/download/";
    private static final int MAX_UPDATE_INFO_BYTES = 524288;
    private static final int STARTUP_CHECK_TIMEOUT_MS = 2500;
    // This native app requires the external rules and content introduced in revision 13 (weapon enhancement pages).
    // Raise it whenever the engine needs files from a newer data revision.
    private static final long REQUIRED_DATA_REVISION = 14;
    private static final AtomicBoolean working = new AtomicBoolean();
    private static volatile Attempt activeAttempt;
    private static boolean retryRequested;
    private static volatile Progress listener;
    private static boolean initialized;
    private static boolean updateDiscoveredThisProcess;
    private static volatile boolean gameOpened;

    public interface Progress {
        void update(String message, long done, long total, boolean retryAvailable);
        void chooseSource(String message);
        void complete();
        void appReady();
        void failed(String message);
    }
    private DataUpdates() {}

    /** One worker owns the files. Its monitor can cancel blocked network IO. */
    private static final class Attempt implements AutoCloseable {
        final Thread worker;
        final Thread monitor;
        volatile boolean cancelled;
        private boolean closed;
        private boolean waiting;
        private HttpURLConnection connection;
        private long lastData, done, total;
        private String message;
        private long idleSeconds;

        Attempt(Thread worker) {
            this.worker = worker;
            monitor = new Thread(() -> {
                for (;;) {
                    HttpURLConnection disconnect = null;
                    synchronized (this) {
                        if (closed) return;
                        if (cancelled) {
                            disconnect = connection;
                            if (disconnect == null) return;
                        } else if (waiting) {
                            long seconds = (System.nanoTime() - lastData) / 1000000000L;
                            while (idleSeconds < seconds) {
                                idleSeconds++;
                                Progress current = listener;
                                if (current != null) current.update(message +
                                    "\nNo answer from the server for " + idleSeconds + " s",
                                    done, total, idleSeconds >= 10);
                            }
                        }
                        if (disconnect == null) {
                            long delay = !waiting ? 1000 : 1000 -
                                ((System.nanoTime() - lastData) / 1000000L) % 1000;
                            try { wait(delay); }
                            catch (InterruptedException ignored) {}
                        }
                    }
                    if (disconnect != null) {
                        disconnect.disconnect();
                        // Cancellation may race the platform's connection initialization.
                        synchronized (this) {
                            if (closed) return;
                            try { wait(100); }
                            catch (InterruptedException ignored) {}
                        }
                    }
                }
            }, "ExviusDownloadMonitor");
        }
        synchronized void status(String text, long completed, long size) {
            message = text;
            done = completed;
            total = size;
            Progress current = listener;
            if (!cancelled && current != null) current.update(waiting && idleSeconds > 0 ?
                text + "\nNo answer from the server for " + idleSeconds + " s" : text,
                completed, size, waiting && idleSeconds >= 10);
        }
        synchronized void connect(HttpURLConnection value) throws IOException {
            checkCancelled();
            connection = value;
            if (!waiting) {
                waiting = true;
                lastData = System.nanoTime();
                idleSeconds = 0;
            }
            notifyAll();
        }
        synchronized void received() throws IOException {
            checkCancelled();
            lastData = System.nanoTime();
            if (idleSeconds > 0) {
                idleSeconds = 0;
                status(message, done, total);
            }
        }
        synchronized void disconnected() {
            connection = null;
        }
        synchronized void finishedTransfer() {
            waiting = false;
            idleSeconds = 0;
            status(message, done, total);
        }
        synchronized void cancel() {
            cancelled = true;
            worker.interrupt();
            monitor.interrupt();
        }
        @Override public void close() {
            synchronized (this) { closed = true; }
            monitor.interrupt();
            // Do not leave an old monitor disconnecting while a replacement starts.
            boolean interrupted = Thread.interrupted();
            for (;;) {
                try { monitor.join(); break; }
                catch (InterruptedException ignored) { interrupted = true; }
            }
            if (interrupted && !cancelled) worker.interrupt();
        }
    }
    private static void checkCancelled() throws IOException {
        Attempt attempt = activeAttempt;
        if (attempt != null && attempt.cancelled) throw new IOException("Download cancelled");
    }
    private static void received() throws IOException {
        Attempt attempt = activeAttempt;
        if (attempt != null) attempt.received();
    }
    private static void connect(HttpURLConnection connection) throws IOException {
        Attempt attempt = activeAttempt;
        if (attempt != null) attempt.connect(connection);
    }
    private static void disconnected() {
        Attempt attempt = activeAttempt;
        if (attempt != null) attempt.disconnected();
    }
    private static void finishedTransfer() {
        Attempt attempt = activeAttempt;
        if (attempt != null) attempt.finishedTransfer();
    }

    static synchronized void initialize(Context context) {
        if (initialized) return;
        initialized = true;
        ((Application) context.getApplicationContext()).registerActivityLifecycleCallbacks(
            new Application.ActivityLifecycleCallbacks() {
                public void onActivityResumed(Activity activity) {}
                public void onActivityPaused(Activity activity) {}
                public void onActivityCreated(Activity activity, Bundle state) {
                    if (activity.getClass().getName().equals("com.square_enix.android_googleplay.FFBEWW.Lapis"))
                        gameOpened = true;
                }
                public void onActivityStarted(Activity activity) {}
                public void onActivityStopped(Activity activity) {}
                public void onActivitySaveInstanceState(Activity activity, Bundle state) {}
                public void onActivityDestroyed(Activity activity) {}
            });
    }

    private static File state(Context context, String name) {
        return new File(context.getFilesDir(), "exvius/data/" + name);
    }
    public static File dataRoot(Context context) { return state(context, "static"); }
    public static boolean gameOpened() { return gameOpened; }
    public static boolean hasPending(Context context) { return state(context, "pending.json").isFile(); }
    public static boolean clientAssetsMissing(Context context) {
        return installedManifestComplete(context, REQUIRED_DATA_REVISION, false) && !GameAssets.archive(context).isFile();
    }
    private static boolean installedManifestComplete(Context context, long required, boolean pinned) {
        try {
            JSONObject current = installed(context);
            long revision = current.optLong("revision", 0);
            if (pinned ? revision != required : revision < required) return false;
            JSONArray packs = current.optJSONArray("packs");
            if (packs == null || packs.length() < 1) return false;
            for (int i = 0; i < packs.length(); i++) {
                JSONObject pack = packs.getJSONObject(i);
                if (pack.optString("id").isEmpty() ||
                    !pack.optString("sha256").matches("[a-f0-9]{64}") ||
                    pack.optLong("unpackedSize", 0) < 1) return false;
            }
            return true;
        } catch (Exception error) {
            android.util.Log.w("ExviusUpdates", "Installed data manifest is unreadable", error);
            return false;
        }
    }
    public static boolean ready(Context context) {
        if (hasPending(context)) return false;
        try {
            JSONObject bundled = bundledManifest(context);
            long required = bundled == null ? REQUIRED_DATA_REVISION : bundled.getLong("revision");
            return installedManifestComplete(context, required, bundled != null) && requiredFilesPresent(context);
        } catch (Exception error) {
            android.util.Log.w("ExviusUpdates", "Bundled data manifest is unreadable", error);
            return false;
        }
    }
    private static boolean requiredFilesPresent(Context context) {
        return GameAssets.archive(context).isFile() &&
            new File(dataRoot(context), "mst_decoded/F_UNIT_MST.ndjson").isFile() &&
            new File(context.getFilesDir(), "mst/Ver9001_YW9MUm2H.dat").isFile();
    }
    private static SharedPreferences preferences(Context context) {
        return context.getSharedPreferences("offline_updates", Context.MODE_PRIVATE);
    }
    private static DownloadManager downloads(Context context) {
        return (DownloadManager) context.getSystemService(Context.DOWNLOAD_SERVICE);
    }
    private static boolean online(Context context) {
        ConnectivityManager manager = (ConnectivityManager) context.getSystemService(Context.CONNECTIVITY_SERVICE);
        NetworkCapabilities capabilities = manager.getNetworkCapabilities(manager.getActiveNetwork());
        return capabilities != null && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
    }
    private static int appVersion(Context context) throws Exception {
        return context.getPackageManager().getPackageInfo(context.getPackageName(), 0).versionCode;
    }
    private static String read(File file) throws IOException {
        if (file.length() > MAX_UPDATE_INFO_BYTES) throw new IOException("Update information is too large");
        try (FileInputStream input = new FileInputStream(file)) {
            return readUpdateInfo(input);
        }
    }

    private static String readUpdateInfo(InputStream input) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int count;
        while ((count = input.read(buffer)) != -1) {
            received();
            if (output.size() + count > MAX_UPDATE_INFO_BYTES) throw new IOException("Update information is too large");
            output.write(buffer, 0, count);
        }
        return new String(output.toByteArray(), StandardCharsets.UTF_8);
    }

    private static JSONObject fetchLatest(Context context, boolean checkOnly) throws Exception {
        File updateFolder = context.getExternalFilesDir("updates");
        File copied = updateFolder == null ? null : new File(updateFolder, "latest.json");
        JSONObject manual = null;
        if (copied != null && copied.isFile()) {
            try {
                manual = new JSONObject(read(copied));
                validate(manual);
            } catch (IOException | org.json.JSONException invalid) {
                manual = null;
            }
            if (!copied.delete()) throw new IOException("Cannot remove copied latest.json");
        }
        if (preferences(context).getLong("download_latest", -1) >= 0)
            clearDownload(context, "latest", ".json");
        if (manual != null) return manual;
        if (checkOnly && !online(context)) return null;
        int attempts = checkOnly ? 1 : 3;
        int timeout = checkOnly ? STARTUP_CHECK_TIMEOUT_MS : 30000;
        Exception lastError = null;
        for (int attempt = 1; attempt <= attempts; attempt++) {
            checkCancelled();
            progress(attempt == 1 ? "Checking for game data..." :
                "Checking for game data... (attempt " + attempt + " of 3)", 0, 0);
            try {
                HttpURLConnection connection = (HttpURLConnection) new URL(LATEST).openConnection();
                connection.setConnectTimeout(timeout);
                connection.setReadTimeout(timeout);
                connection.setInstanceFollowRedirects(true);
                connection.setRequestProperty("Accept-Encoding", "identity");
                try {
                    connect(connection);
                    int code = connection.getResponseCode();
                    received();
                    if (code != HttpURLConnection.HTTP_OK)
                        throw new IOException("Game data server returned HTTP " + code);
                    try (InputStream input = connection.getInputStream()) {
                        JSONObject manifest = new JSONObject(readUpdateInfo(input));
                        validate(manifest);
                        finishedTransfer();
                        return manifest;
                    }
                } finally {
                    connection.disconnect();
                    disconnected();
                }
            } catch (IOException | org.json.JSONException error) {
                checkCancelled();
                lastError = error;
                if (attempt < attempts) Thread.sleep(attempt == 1 ? 2000 : 5000);
            }
        }
        if (checkOnly) throw lastError;
        throw new IOException("The game data check failed after 3 attempts. Check your connection and tap Retry. " +
            lastError.getMessage(), lastError);
    }
    private static void write(File file, String text) throws IOException {
        File parent = file.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("Cannot create update folder");
        File partial = new File(parent, file.getName() + ".new");
        try (FileOutputStream output = new FileOutputStream(partial)) {
            output.write(text.getBytes(StandardCharsets.UTF_8));
            output.getFD().sync();
        }
        try {
            android.system.Os.rename(partial.getPath(), file.getPath());
        } catch (android.system.ErrnoException error) {
            throw new IOException("Cannot save update information", error);
        }
    }
    private static JSONObject installed(Context context) throws Exception {
        File file = state(context, "installed.json");
        return file.isFile() ? new JSONObject(read(file)) : new JSONObject();
    }
    private static boolean installedPack(JSONObject current, JSONObject pack) throws Exception {
        JSONArray packs = current.optJSONArray("packs");
        if (packs == null) return false;
        for (int i = 0; i < packs.length(); i++) {
            JSONObject row = packs.getJSONObject(i);
            if (pack.getString("id").equals(row.optString("id")) &&
                pack.getString("sha256").equals(row.optString("sha256"))) return true;
        }
        return false;
    }
    private static void validate(JSONObject manifest) throws Exception {
        if (manifest.getInt("schema") != 1 || manifest.getLong("revision") < 1 ||
            manifest.getInt("minAppVersionCode") < 1)
            throw new IOException("Unsupported update information");
        JSONObject app = manifest.optJSONObject("app");
        if (app != null && (!app.getString("url").startsWith(ASSETS) ||
            !app.getString("sha256").matches("[a-f0-9]{64}") ||
            app.getInt("versionCode") < 1 || app.getLong("size") < 1))
            throw new IOException("Invalid app update information");
        JSONArray packs = manifest.getJSONArray("packs");
        if (packs.length() < 1 || packs.length() > 1000) throw new IOException("Invalid data pack list");
        java.util.HashSet<String> ids = new java.util.HashSet<>();
        for (int i = 0; i < packs.length(); i++) {
            JSONObject pack = packs.getJSONObject(i);
            if (!pack.getString("id").matches("[a-zA-Z0-9_-]{1,80}") || !ids.add(pack.getString("id")) ||
                !pack.getString("url").startsWith(ASSETS) ||
                !pack.getString("sha256").matches("[a-f0-9]{64}") ||
                pack.getLong("size") < 1 || pack.getLong("size") >= 2147483648L ||
                pack.getLong("unpackedSize") < 1)
                throw new IOException("Invalid data pack information");
        }
    }
    private static File downloadFile(Context context, String key, String suffix) throws IOException {
        File folder = context.getExternalFilesDir("updates");
        if (folder == null || (!folder.isDirectory() && !folder.mkdirs()))
            throw new IOException("Download storage is unavailable");
        return new File(folder, key + suffix);
    }
    private static void progress(String text, long done, long total) {
        Attempt attempt = activeAttempt;
        if (attempt != null) {
            attempt.status(text, done, total);
            return;
        }
        Progress current = listener;
        if (current != null) current.update(text, done, total, false);
    }

    private static File resumableDownload(Context context, String key, String url, String suffix,
                                          long base, long total, String label) throws Exception {
        String preference = "download_" + key;
        SharedPreferences saved = preferences(context);
        long staleId = saved.getLong(preference, -1);
        if (staleId >= 0) {
            downloads(context).remove(staleId);
            saved.edit().remove(preference).commit();
        }
        File target = downloadFile(context, key, suffix);
        int failuresWithoutProgress = 0;
        for (;;) {
            checkCancelled();
            if (!online(context)) throw new IOException("Connect to the internet to finish the game data installation.");
            long before = target.isFile() ? target.length() : 0;
            try {
                resumeHttp(context, target, url, base, total, label);
                return target;
            } catch (IOException error) {
                checkCancelled();
                long after = target.isFile() ? target.length() : 0;
                failuresWithoutProgress = after > before ? 0 : failuresWithoutProgress + 1;
                progress(label + "\nResuming after interruption...", base + after, total);
                if (failuresWithoutProgress >= 5) throw error;
                Thread.sleep(2000);
            }
        }
    }

    private static void resumeHttp(Context context, File target, String url,
                                   long base, long total, String label) throws IOException {
        long offset = target.isFile() ? target.length() : 0;
        HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
        connection.setConnectTimeout(30000);
        connection.setReadTimeout(30000);
        connection.setInstanceFollowRedirects(true);
        connection.setRequestProperty("Accept-Encoding", "identity");
        if (offset > 0) connection.setRequestProperty("Range", "bytes=" + offset + "-");
        progress(downloadMessage(label, base + offset, total, 0), base + offset, total);
        try {
            connect(connection);
            int code = connection.getResponseCode();
            received();
            if (code == 416) {
                finishedTransfer();
                return;
            }
            boolean append;
            if (code == HttpURLConnection.HTTP_PARTIAL) {
                append = true;
            } else if (code == HttpURLConnection.HTTP_OK) {
                append = false;
                offset = 0;
            } else {
                throw new IOException("Game data server returned HTTP " + code);
            }
            long responseBytes = connection.getContentLengthLong();
            long expected = responseBytes >= 0 ? offset + responseBytes : -1;
            String contentRange = connection.getHeaderField("Content-Range");
            if (contentRange != null) {
                int slash = contentRange.lastIndexOf('/');
                if (slash >= 0) {
                    try { expected = Long.parseLong(contentRange.substring(slash + 1)); }
                    catch (NumberFormatException ignored) {}
                }
            }
            long completed = offset;
            long speedBytes = offset;
            long speedTime = System.currentTimeMillis();
            double bytesPerSecond = 0;
            try (InputStream input = connection.getInputStream();
                 FileOutputStream output = new FileOutputStream(target, append)) {
                byte[] buffer = new byte[262144];
                int count;
                long reported = completed;
                while ((count = input.read(buffer)) != -1) {
                    received();
                    output.write(buffer, 0, count);
                    completed += count;
                    long now = System.currentTimeMillis();
                    if (now - speedTime >= 1000) {
                        bytesPerSecond = (completed - speedBytes) * 1000.0 / (now - speedTime);
                        speedBytes = completed;
                        speedTime = now;
                    }
                    if (completed - reported >= 1048576 || now - speedTime == 0) {
                        reported = completed;
                        progress(downloadMessage(label, base + completed, total, bytesPerSecond),
                            base + completed, total);
                    }
                }
                progress(downloadMessage(label, base + completed, total, bytesPerSecond),
                    base + completed, total);
                output.getFD().sync();
            }
            if (expected >= 0 && completed != expected)
                throw new IOException("The game data connection closed early");
            finishedTransfer();
        } finally {
            connection.disconnect();
            disconnected();
        }
    }

    private static String transferRate(double bytesPerSecond) {
        if (bytesPerSecond < 1) return "measuring speed";
        if (bytesPerSecond >= 1048576)
            return String.format(Locale.ROOT, "%.1f MB/s", bytesPerSecond / 1048576.0);
        return Math.max(1, Math.round(bytesPerSecond / 1024.0)) + " KB/s";
    }

    private static String downloadMessage(String label, long completed, long total,
                                          double bytesPerSecond) {
        return label + "\n" +
            String.format(Locale.ROOT, "%,d / %,d MB", completed / 1048576, total / 1048576) +
            "\n" + transferRate(bytesPerSecond);
    }

    private static File verifiedPack(Context context, JSONObject pack, long base, long total,
                                     int index, int count) throws Exception {
        String hash = pack.getString("sha256"), key = "data_" + hash;
        File file = downloadFile(context, key, ".zip");
        File verified = downloadFile(context, key, ".verified");
        long expectedSize = pack.getLong("size");
        boolean complete = file.isFile() && file.length() == expectedSize;
        if (!complete)
            file = resumableDownload(context, key, pack.getString("url"), ".zip", base, total,
                "Downloading game data\nPack " + (index + 1) + " of " + count);
        if (file.length() != expectedSize) {
            clearDownload(context, key, ".zip");
            throw new IOException("Downloaded file has the wrong size. Please retry.");
        }
        if (!complete || !verified.isFile() || !read(verified).equals(hash)) {
            progress("Checking downloaded game data...", base, total);
            if (!DataPack.sha256(file).equals(hash)) {
                clearDownload(context, key, ".zip");
                throw new IOException("Game data verification failed. Please retry.");
            }
            write(verified, hash);
        }
        return file;
    }
    private static void clearDownload(Context context, String key, String suffix) throws Exception {
        long id = preferences(context).getLong("download_" + key, -1);
        if (id >= 0) downloads(context).remove(id);
        preferences(context).edit().remove("download_" + key).commit();
        downloadFile(context, key, suffix).delete();
        downloadFile(context, key, ".verified").delete();
    }
    /** Both sources use the same verified prefix and per-pack recovery journal. */
    private static final class InstallPlan {
        final JSONArray packs, completed;
        final File journalFile;
        final boolean[] present;
        boolean migrating;
        long bytesNeeded;

        // A preview upgrade can interrupt the first install. Only carry the old
        // journal forward if every pack it described still has the same position
        // and digest. Applying overlapping packs out of order changes final files.
        private boolean matchesPrevious(Context context, long previous) throws Exception {
            File pending = state(context, "pending.json");
            if (!pending.isFile()) return false;
            JSONObject old = new JSONObject(read(pending));
            JSONArray prefix = old.optJSONArray("packs");
            if (old.optLong("revision") != previous || prefix == null ||
                prefix.length() < 1 || prefix.length() > packs.length()) return false;
            for (int i = 0; i < prefix.length(); i++) {
                JSONObject a = prefix.getJSONObject(i), b = packs.getJSONObject(i);
                if (!b.getString("id").equals(a.optString("id")) ||
                    !b.getString("sha256").equals(a.optString("sha256"))) return false;
            }
            return true;
        }

        InstallPlan(Context context, JSONObject manifest, boolean repairAssets) throws Exception {
            JSONObject current = installed(context);
            packs = manifest.getJSONArray("packs");
            journalFile = state(context, "install-progress.json");
            JSONObject journal = journalFile.isFile() ? new JSONObject(read(journalFile)) : new JSONObject();
            long revision = manifest.getLong("revision"), previous = journal.optLong("revision");
            migrating = previous > 0 && previous < revision && matchesPrevious(context, previous);
            JSONArray entries = previous == revision || migrating ?
                journal.optJSONArray("completed") : null;
            completed = entries != null ? entries : new JSONArray();
            java.util.HashSet<String> hashes = new java.util.HashSet<>();
            for (int i = 0; i < completed.length(); i++) hashes.add(completed.getString(i));
            // For the pinned previews, later releases replace the old client-assets APK.
            // Replay its final writer instead of restoring the superseded r38 copy.
            String assetPack = revision == 54 ? "content-r54" : revision == 50 ? "content-r50" :
                revision == 39 ? "trust-reward-ids-r39" : "client-assets";
            present = new boolean[packs.length()];
            for (int i = 0; i < packs.length(); i++) {
                JSONObject pack = packs.getJSONObject(i);
                boolean force = repairAssets && pack.getString("id").equals(assetPack);
                present[i] = !force && (installedPack(current, pack) || hashes.contains(pack.getString("sha256")));
                if (!present[i]) bytesNeeded += pack.getLong("size");
            }
        }

        void save(long revision) throws Exception {
            write(journalFile, new JSONObject().put("revision", revision).put("completed", completed).toString());
        }
    }

    private static void installData(Context context, JSONObject manifest, boolean repairAssets,
                                    OfflineBundle local) throws Exception {
        File pendingFile = state(context, "pending.json");
        InstallPlan plan = new InstallPlan(context, manifest, repairAssets);
        JSONArray packs = plan.packs;
        long transferred = 0;
        final long total = plan.bytesNeeded;
        for (int i = 0; i < packs.length(); i++) {
            JSONObject pack = packs.getJSONObject(i);
            boolean present = plan.present[i];
            File archive = null;
            if (local != null) {
                final long base = transferred;
                final String label = (present ? "正在跳过已安装的资源" : "正在读取并校验资源") +
                    packNumber(i, packs.length());
                archive = local.stage(pack.getString("id"), pack.getLong("size"), pack.getString("sha256"),
                    present, n -> progress(label, present ? base : base + n, total));
            }
            if (present) continue;
            if (local == null) {
                archive = verifiedPack(context, pack, transferred, total, i, packs.length());
                progress("Installing game data (" + (i + 1) + "/" + packs.length() + ")...",
                    transferred + pack.getLong("size"), total);
            } else {
                progress("正在安装资源" + packNumber(i, packs.length()), transferred + pack.getLong("size"), total);
            }
            if (plan.migrating) {
                plan.save(manifest.getLong("revision"));
                plan.migrating = false;
            }
            startDataInstall(pendingFile, manifest);
            try {
                DataPack.extract(archive, context.getFilesDir(), pack.getLong("unpackedSize"));
            } catch (IOException error) {
                if (local != null) throw new OfflineBundle.Problem("分包安装失败。请检查剩余空间，然后重新选择资源包继续。", error);
                clearDownload(context, "data_" + pack.getString("sha256"), ".zip");
                throw new IOException("A game data pack could not be installed. Please retry.", error);
            }
            transferred += pack.getLong("size");
            plan.completed.put(pack.getString("sha256"));
            plan.save(manifest.getLong("revision"));
            if (local == null) clearDownload(context, "data_" + pack.getString("sha256"), ".zip");
        }
        if (local != null) local.finish();
        if (!requiredFilesPresent(context))
            throw new IOException("The downloaded game data is incomplete");
        File registryFile = state(context, "registry.json");
        JSONObject registry = new JSONObject(read(registryFile));
        SharedPreferences.Editor registryEdit = context.getSharedPreferences("gamedata", Context.MODE_PRIVATE).edit();
        Iterator<String> keys = registry.keys();
        while (keys.hasNext()) {
            String key = keys.next();
            if (!key.startsWith("keyF_")) throw new IOException("Invalid resource registry key");
            registryEdit.putString(key, registry.getString(key));
        }
        startDataInstall(pendingFile, manifest);
        if (!registryEdit.commit()) throw new IOException("Cannot save game resource versions");
        write(state(context, "installed.json"), manifest.toString());
        if (!pendingFile.delete()) throw new IOException("Cannot finish the game data installation. Please retry.");
        plan.journalFile.delete();
        for (int i = 0; i < packs.length(); i++)
            clearDownload(context, "data_" + packs.getJSONObject(i).getString("sha256"), ".zip");
    }
    private static void startDataInstall(File pendingFile, JSONObject manifest) throws Exception {
        checkCancelled();
        if (gameOpened) throw new IOException("Fully close Exvius and reopen it to install the update.");
        if (!pendingFile.isFile() ||
                new JSONObject(read(pendingFile)).getLong("revision") < manifest.getLong("revision"))
            write(pendingFile, manifest.toString());
    }
    static String downloadLabel(Context context, boolean repairAssets) {
        try {
            long bytes = new InstallPlan(context, bundledManifest(context), repairAssets).bytesNeeded;
            if (bytes == 0) return "继续安装";
            String size;
            if (bytes >= 1000000000L) {
                long hundredths = (bytes + 5000000L) / 10000000L;
                size = digits(hundredths / 100) + "．" + digits(hundredths % 100 + 100).substring(1) + " ＧＢ";
            } else {
                size = digits((bytes + 999999L) / 1000000L) + " ＭＢ";
            }
            return "联网下载（约" + size + "）";
        } catch (Exception invalid) {
            return "联网下载资源";
        }
    }

    private static String digits(long value) {
        StringBuilder text = new StringBuilder();
        for (char ch : Long.toString(value).toCharArray()) text.append((char) ('０' + ch - '0'));
        return text.toString();
    }

    private static String packNumber(int i, int count) {
        return "（" + digits(i + 1) + "／" + digits(count) + "）";
    }

    public static synchronized void prepare(Context context, Progress progress, boolean repairAssets) {
        if (!working.get() && (repairAssets || !ready(context))) {
            try {
                JSONObject manifest = bundledManifest(context);
                if (manifest != null) {
                    validate(manifest);
                    long revision = manifest.getLong("revision");
                    long existing = installed(context).optLong("revision");
                    if (existing > revision) {
                        progress.failed("现有游戏资源版本较新，请升级简中客户端。");
                        return;
                    }
                    String guidance = existing > 0 && existing < revision && !repairAssets ?
                        "当前为 ｒ" + digits(existing) + "，可选对应增量包或完整包。" :
                        "请选择完整资源包，无需解压。";
                    progress.chooseSource("安装游戏资源　ｒ" + digits(revision) + "\n" + guidance +
                        "\n已安装的分包会自动跳过。");
                    return;
                }
            } catch (Exception error) {
                progress.failed("无法读取资源版本信息。请检查安装包。");
                return;
            }
        }
        listener = progress;
        begin(context.getApplicationContext(), repairAssets, null);
    }
    static synchronized void importBundle(Context context, Progress progress, boolean repairAssets, Uri uri) {
        listener = progress;
        begin(context.getApplicationContext(), repairAssets, uri);
    }
    public static synchronized void retry(Context context, Progress progress, boolean repairAssets) {
        listener = progress;
        if (working.get()) {
            retryRequested = true;
            if (activeAttempt != null) activeAttempt.cancel();
        } else {
            begin(context.getApplicationContext(), repairAssets, null);
        }
    }
    public static synchronized void detach(Progress progress) { if (listener == progress) listener = null; }
    private static synchronized void begin(Context context, boolean repairAssets, Uri source) {
        if (!working.compareAndSet(false, true)) return;
        new Thread(() -> {
            for (;;) {
                Attempt attempt = new Attempt(Thread.currentThread());
                synchronized (DataUpdates.class) {
                    activeAttempt = attempt;
                    if (retryRequested) attempt.cancel();
                }
                attempt.monitor.start();
                String failure = null;
                boolean appReady = false;
                try {
                    appReady = prepareStartup(context, repairAssets, source);
                    if (!appReady && !ready(context))
                        failure = "The downloaded game data is incomplete. Please retry.";
                } catch (Exception error) {
                    android.util.Log.w("ExviusUpdates", "Update unavailable: " + error.getClass().getSimpleName());
                    failure = error.getMessage() == null ?
                        "Game data could not be downloaded. Please retry." : error.getMessage();
                    if (!(error instanceof OfflineBundle.Problem)) {
                        if (source != null) failure = "导入中断。请检查文件与可用空间，重新选择资源包即可继续。";
                        else if (hasBundledManifest(context))
                            failure = "下载未完成。请检查网络和可用空间，或选择本地资源包继续。";
                    }
                } finally {
                    attempt.close();
                }
                synchronized (DataUpdates.class) {
                    activeAttempt = null;
                    if (retryRequested) {
                        retryRequested = false;
                        continue;
                    }
                    Progress current = listener;
                    listener = null;
                    working.set(false);
                    if (current != null) {
                        if (failure != null && source != null) current.chooseSource(failure);
                        else if (failure != null) current.failed(failure);
                        else if (appReady) current.appReady();
                        else current.complete();
                    }
                }
                return;
            }
        }, "ExviusDataDownload").start();
    }
    static boolean hasBundledManifest(Context context) {
        try { return bundledManifest(context) != null; }
        catch (Exception invalid) { return false; }
    }

    private static JSONObject bundledManifest(Context context) throws Exception {
        try (InputStream input = context.getAssets().open("preview-data-manifest.json")) {
            return new JSONObject(readUpdateInfo(input));
        } catch (java.io.FileNotFoundException missing) {
            return null;
        }
    }

    private static boolean prepareStartup(Context context, boolean repairAssets, Uri source) throws Exception {
        if (gameOpened) throw new IOException("Fully close Exvius and reopen it to install the update.");
        cancelLegacyDownloads(context);
        int version = appVersion(context);
        JSONObject bundled = bundledManifest(context);
        if (bundled == null) {
            if (source != null) throw new OfflineBundle.Problem("此版本未内置资源清单。");
            return prepareUpstream(context, repairAssets, version);
        }

        // The translated files and preview signing key have their own release lifecycle.
        validate(bundled);
        if (bundled.getInt("minAppVersionCode") > version)
            throw new OfflineBundle.Problem("请先安装匹配的简中版本。");
        long revision = bundled.getLong("revision");
        long installedRevision = installed(context).optLong("revision");
        File pending = state(context, "pending.json");
        if (installedRevision > revision ||
            (pending.isFile() && new JSONObject(read(pending)).getLong("revision") > revision))
            throw new OfflineBundle.Problem("现有游戏资源版本较新，请升级简中客户端。");
        String apkHash = pendingApk(context);
        if (apkHash != null) clearPendingApk(context, apkHash);
        File available = state(context, "available.json");
        if (available.isFile() && !available.delete())
            throw new IOException("Cannot clear the incompatible app update. Please retry.");
        File staging = new File(context.getCacheDir(), "offline-import.part");
        if (staging.exists() && !staging.delete()) throw new OfflineBundle.Problem("无法清理导入临时文件。");
        if (repairAssets || installedRevision < revision || !ready(context)) {
            try (OfflineBundle local = source == null ? null : new OfflineBundle(
                    context.getContentResolver().openInputStream(source), revision, staging)) {
                installData(context, bundled, repairAssets, local);
            }
        }
        return false;
    }

    private static boolean prepareUpstream(Context context, boolean repairAssets, int version) throws Exception {
        String apkHash = pendingApk(context);
        if (apkHash != null) {
            File apk = downloadFile(context, "app_" + apkHash, ".apk");
            if (preferences(context).getInt("pending_apk_version", 0) > version &&
                apk.isFile() && DataPack.sha256(apk).equals(apkHash)) return true;
            clearPendingApk(context, apkHash);
        }

        File available = state(context, "available.json");
        File pending = state(context, "pending.json");
        File installedFile = state(context, "installed.json");
        JSONObject manifest;
        if (pending.isFile()) {
            manifest = new JSONObject(read(pending));
        } else if (repairAssets && installedFile.isFile()) {
            manifest = new JSONObject(read(installedFile));
        } else if (available.isFile() && !updateDiscoveredThisProcess) {
            manifest = new JSONObject(read(available));
        } else if (!repairAssets && ready(context)) {
            if (!updateDiscoveredThisProcess) discoverUpdate(context, available, version);
            return false;
        } else {
            manifest = fetchLatest(context, false);
            write(available, manifest.toString());
        }

        validate(manifest);
        JSONObject app = manifest.optJSONObject("app");
        if (app != null && app.getInt("versionCode") > version) {
            if (!pending.isFile()) write(available, manifest.toString());
            downloadApp(context, app);
            return true;
        }
        if (manifest.getInt("minAppVersionCode") > version)
            throw new IOException("A newer Exvius app is required for this update.");
        if (repairAssets || !ready(context) || manifest.getLong("revision") > installed(context).optLong("revision"))
            installData(context, manifest, repairAssets, null);
        if (!repairAssets && available.isFile() && !available.delete())
            throw new IOException("Cannot clear the finished update. Please retry.");
        return false;
    }
    private static void discoverUpdate(Context context, File available, int version) {
        try {
            JSONObject manifest = fetchLatest(context, true);
            if (manifest == null) return;
            JSONObject app = manifest.optJSONObject("app");
            int offeredVersion = app == null ? version : app.getInt("versionCode");
            if (manifest.getInt("minAppVersionCode") > Math.max(version, offeredVersion)) return;
            if (manifest.getLong("revision") > installed(context).optLong("revision") ||
                offeredVersion > version) {
                write(available, manifest.toString());
                updateDiscoveredThisProcess = true;
            }
        } catch (Exception error) {
            android.util.Log.i("ExviusUpdates", "Startup update check skipped: " + error.getClass().getSimpleName());
        }
    }
    private static void downloadApp(Context context, JSONObject app) throws Exception {
        String url = app.getString("url"), hash = app.getString("sha256");
        File apk = resumableDownload(context, "app_" + hash, url, ".apk", 0, app.getLong("size"),
            "Downloading app update...");
        if (apk.length() != app.getLong("size") || !DataPack.sha256(apk).equals(hash)) {
            clearPendingApk(context, hash);
            throw new IOException("App update verification failed. Please retry.");
        }
        if (!preferences(context).edit().putString("pending_apk", hash)
            .putInt("pending_apk_version", app.getInt("versionCode")).commit())
            throw new IOException("Cannot save the verified app update. Please retry.");
    }
    private static void cancelLegacyDownloads(Context context) {
        SharedPreferences saved = preferences(context);
        SharedPreferences.Editor edit = null;
        java.util.HashSet<Long> jobs = new java.util.HashSet<>();
        for (java.util.Map.Entry<String, ?> entry : saved.getAll().entrySet()) {
            String key = entry.getKey();
            if (!(entry.getValue() instanceof Number)) continue;
            if (!key.startsWith("download_") && !key.equals("pending_apk")) continue;
            long id = ((Number) entry.getValue()).longValue();
            if (id >= 0) jobs.add(id);
            if (edit == null) edit = saved.edit();
            edit.remove(key);
            if (key.equals("pending_apk")) edit.remove("pending_apk_version");
        }
        for (long id : jobs) downloads(context).remove(id);
        if (edit != null) edit.commit();
    }
    private static String pendingApk(Context context) {
        Object pending = preferences(context).getAll().get("pending_apk");
        return pending instanceof String && ((String) pending).matches("[a-f0-9]{64}") ? (String) pending : null;
    }
    private static void clearPendingApk(Context context, String hash) throws IOException {
        File apk = downloadFile(context, "app_" + hash, ".apk");
        if (apk.exists() && !apk.delete()) throw new IOException("Cannot remove the app update. Please retry.");
        SharedPreferences saved = preferences(context);
        if (hash.equals(saved.getAll().get("pending_apk")))
            saved.edit().remove("pending_apk").remove("pending_apk_version").commit();
    }
    static boolean openInstaller(DataDownloadActivity activity) throws Exception {
        if (gameOpened || activity.isFinishing()) return false;
        String hash = pendingApk(activity);
        if (hash == null || preferences(activity).getInt("pending_apk_version", 0) <= appVersion(activity))
            throw new IOException("The app update is no longer available. Please retry.");
        File apk = downloadFile(activity, "app_" + hash, ".apk");
        if (!apk.isFile()) throw new IOException("The app update file is missing. Please retry.");
        if (android.os.Build.VERSION.SDK_INT >= 26 && !activity.getPackageManager().canRequestPackageInstalls()) {
            activity.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:" + activity.getPackageName())));
            return true;
        }
        Uri uri = new Uri.Builder().scheme("content").authority(activity.getPackageName() + ".fileprovider")
            .appendPath("updates").appendPath(apk.getName()).build();
        activity.startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(uri,
            "application/vnd.android.package-archive").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
        return false;
    }
}
