package com.exvius.local;

import android.app.Application;
import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.security.MessageDigest;
import java.util.Locale;
import org.json.JSONObject;

/** In the private save handoff process. No URI addresses a file, arbitrary slot or preference. */
public final class EditorProvider extends ContentProvider {
    private static final String GAME = "com.exvius.offline.zhcn";
    private static final String EDITOR = "dev.fangda.lapiseditor";
    private static final String EDITOR_SHA256 = "25025b9218c0ed922e0bf033cd53252e2e9d96180e7e2cefcaf57ea6ceb07ead";
    private EditorCampaign.Rules rules;

    @Override public boolean onCreate() { return true; }

    private void authenticate(Context c, int uid) {
        try {
            PackageManager pm = c.getPackageManager();
            PackageInfo info = pm.getPackageInfo(EDITOR, PackageManager.GET_SIGNING_CERTIFICATES);
            Signature[] certs = info.signingInfo.getApkContentsSigners();
            String[] owners = pm.getPackagesForUid(uid);
            if (info.applicationInfo.uid == uid && owners != null && owners.length == 1
                    && EDITOR.equals(owners[0]) && certs.length == 1) {
                StringBuilder hex = new StringBuilder();
                for (byte b : MessageDigest.getInstance("SHA-256").digest(certs[0].toByteArray()))
                    hex.append(String.format(Locale.ROOT, "%02x", b & 255));
                if (EDITOR_SHA256.contentEquals(hex)) return;
            }
        } catch (Exception ignored) { /* Deny unknown, ambiguous and unavailable identities. */ }
        throw new SecurityException("Untrusted editor");
    }

    private static Bundle status(String code) {
        Bundle result = new Bundle();
        result.putString("status", code);
        result.putInt("protocol", 1);
        return result;
    }

    @Override public Bundle call(String method, String arg, Bundle extras) {
        Context c = getContext();
        if (Build.VERSION.SDK_INT < 30 || !GAME.equals(c.getPackageName())
                || !(GAME + ":save_restart").equals(Application.getProcessName())
                || !EDITOR.equals(getCallingPackage())) throw new SecurityException("Untrusted caller");
        int uid = Binder.getCallingUid();
        long token = Binder.clearCallingIdentity();
        try {
            authenticate(c, uid);
            if (!"read".equals(method) && !"apply".equals(method) && !"undo".equals(method))
                return status("unsupported");
            try {
                synchronized (EditorGate.class) {
                    if (EditorGate.profileHandoffs != 0) return status("busy");
                    return access(c, method, arg, extras);
                }
            } catch (EditorStore.Problem problem) {
                return status(problem.code);
            } catch (org.json.JSONException | ArithmeticException | IllegalArgumentException invalid) {
                return status("invalid");
            } catch (Exception failure) {
                android.util.Log.w("EditorLink", "Save access failed: " + failure.getClass().getSimpleName());
                return status("io");
            }
        } finally {
            Binder.restoreCallingIdentity(token);
        }
    }

    private static int activeSlot(Context c) throws Exception {
        if (!SaveSlots.index(c).isFile()) throw new EditorStore.Problem("missing");
        if (SaveSlots.deleteJournal(c).exists() || new File(SaveSlots.deleteJournal(c) + ".bak").exists()
                || new File(SaveTransferActivity.journal(c) + ".bak").exists()
                || (SaveTransferActivity.journal(c).exists()
                    && !"installed".equals(SaveTransferActivity.readJournal(c).getString("state"))))
            throw new EditorStore.Problem("busy");
        return SaveSlots.catalogue(c).getInt("active");
    }

    private Bundle access(Context c, String method, String expected, Bundle extras) throws Exception {
        if (extras == null || extras.getInt("protocol") != 1) return status("unsupported");
        try (RandomAccessFile gate = new RandomAccessFile(EditorGate.file(c), "rw");
             FileLock held = gate.getChannel().tryLock()) {
            if (held == null) return status("busy");
            final int slot = activeSlot(c);
            final int writer = EditorGate.backgroundWriter(c, gate, slot);
            EditorStore store = new EditorStore(slot, SaveSlots.campaign(c, slot),
                    new File(SaveSlots.state(c), "backups/editor"));
            if ("read".equals(method)) {
                byte[] fields = new EditorCampaign(store.original).preview();
                if (fields.length > EditorStore.MAX_SIZE) return status("invalid");
                Bundle reply = status("ok");
                reply.putInt("slot", slot);
                reply.putString("token", store.token);
                reply.putBoolean("undo", store.canUndo());
                reply.putString("label", SaveSlots.cleanName(SaveSlots.row(SaveSlots.catalogue(c), slot).getString("label")));
                reply.putInt("length", fields.length);
                reply.putParcelable("data", openPipeHelper(Uri.parse("content://" + GAME + ".editor/current"),
                        "application/json", null, fields, (pipe, uri, type, opts, data) -> {
                    try (OutputStream stream = new ParcelFileDescriptor.AutoCloseOutputStream(pipe)) {
                        stream.write(data);
                    } catch (IOException closed) { /* The editor closed its end. */ }
                }));
                return reply;
            }

            store.check(expected);
            boolean undo = "undo".equals(method);
            byte[] next;
            if (undo) {
                next = store.previous();
                new EditorCampaign(next);
            } else {
                String changes = extras.getString("changes");
                if (changes == null || changes.length() > 65536) return status("invalid");
                if (rules == null) rules = new EditorCampaign.Rules(c.getAssets().open("editor/limits.tsv"),
                        c.getAssets().open("editor/levels.tsv"));
                next = new EditorCampaign(store.original).apply(new JSONObject(changes), rules);
            }
            String updated = store.commit(expected, next, undo, () -> {
                EditorGate.retire(c, gate, slot, writer);
                try {
                    if (activeSlot(c) != slot) throw new EditorStore.Problem("stale");
                } catch (IOException invalid) { throw invalid; }
                catch (Exception invalid) { throw new IOException("Profile changed", invalid); }
            });
            Bundle reply = status("ok");
            reply.putString("token", updated);
            return reply;
        }
    }

    @Override public Cursor query(Uri uri, String[] projection, String where, String[] args, String order) { return null; }
    @Override public String getType(Uri uri) { return null; }
    @Override public Uri insert(Uri uri, ContentValues values) { throw new SecurityException(); }
    @Override public int delete(Uri uri, String where, String[] args) { throw new SecurityException(); }
    @Override public int update(Uri uri, ContentValues values, String where, String[] args) { throw new SecurityException(); }
}
