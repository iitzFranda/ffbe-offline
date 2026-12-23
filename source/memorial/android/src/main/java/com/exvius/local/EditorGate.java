package com.exvius.local;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.Application;
import android.content.Context;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Excludes the editor while the engine can receive input or a profile is being switched. */
final class EditorGate implements Application.ActivityLifecycleCallbacks {
    // Only accessed under EditorGate.class in the shared :save_restart process.
    static int profileHandoffs;
    private final RandomAccessFile gate;
    private FileLock foreground;
    private final Set<Activity> started = new HashSet<>();
    private boolean played;

    static File file(Context c) { return new File(c.getFilesDir(), "editor-session.lock"); }

    static void watch(Context c) throws IOException {
        if (Build.VERSION.SDK_INT < 30 || !c.getPackageName().equals("com.exvius.offline.zhcn")
                || !c.getPackageName().equals(Application.getProcessName())) return;
        Application app = (Application)c.getApplicationContext();
        app.registerActivityLifecycleCallbacks(new EditorGate(app));
    }

    private EditorGate(Context c) throws IOException {
        gate = new RandomAccessFile(file(c), "rw");
        acquire();
    }

    private void acquire() throws IOException {
        if (foreground != null) return;
        foreground = gate.getChannel().lock();
        gate.seek(0);
        gate.writeInt(Process.myPid());
        gate.writeInt(0);
    }

    private void entering() {
        try { acquire(); }
        catch (IOException error) { throw new IllegalStateException("Cannot guard game save", error); }
    }

    @Override public void onActivityPreCreated(Activity activity, Bundle state) { entering(); }
    @Override public void onActivityPreStarted(Activity activity) { entering(); }
    @Override public void onActivityStarted(Activity activity) {
        started.add(activity);
        if ("com.square_enix.android_googleplay.FFBEWW.Lapis".equals(activity.getClass().getName())) played = true;
    }

    @Override public void onActivityPostStopped(Activity activity) {
        started.remove(activity);
        if (!played || !started.isEmpty() || activity.isChangingConfigurations()
                || SaveSlots.isSwitching() || foreground == null) return;
        try {
            SaveSlots.flushPreferences(activity);
            gate.seek(4);
            gate.writeInt(SaveSlots.active());
            foreground.release();
            foreground = null;
        } catch (IOException | RuntimeException unavailable) {
            android.util.Log.w("EditorGate", "Save editing unavailable until the next background transition");
        }
    }

    @Override public void onActivityCreated(Activity a, Bundle state) {}
    @Override public void onActivityResumed(Activity a) {}
    @Override public void onActivityPaused(Activity a) {}
    @Override public void onActivityStopped(Activity a) {}
    @Override public void onActivitySaveInstanceState(Activity a, Bundle state) {}
    @Override public void onActivityDestroyed(Activity a) { started.remove(a); }

    /** Only the game's own stopped main process can be retired. The caller never supplies a PID. */
    static int backgroundWriter(Context c, RandomAccessFile gate, int slot) throws IOException {
        ActivityManager am = (ActivityManager)c.getSystemService(Context.ACTIVITY_SERVICE);
        List<ActivityManager.RunningAppProcessInfo> list = am.getRunningAppProcesses();
        if (list == null) throw new IOException("Cannot check writer");
        for (ActivityManager.RunningAppProcessInfo info : list) {
            if (info.uid != Process.myUid() || !c.getPackageName().equals(info.processName)) continue;
            gate.seek(0);
            if (info.pid <= 0 || info.pid == Process.myPid() || gate.length() < 8
                    || gate.readInt() != info.pid || gate.readInt() != slot
                    || info.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE)
                throw new EditorStore.Problem("busy");
            return info.pid;
        }
        return 0;
    }

    static void retire(Context c, RandomAccessFile gate, int slot, int writer) throws IOException {
        int current = backgroundWriter(c, gate, slot);
        if (current == 0) return;
        if (writer != current) throw new EditorStore.Problem("busy");
        // Same handoff as SaveRestartActivity. Never write under a still-live cached campaign.
        Process.killProcess(current);
        for (int i = 0; i < 80; i++) {
            try { Os.kill(current, 0); }
            catch (ErrnoException gone) {
                if (gone.errno == OsConstants.ESRCH) return;
                throw new IOException("Cannot confirm handoff");
            }
            SystemClock.sleep(25);
        }
        throw new EditorStore.Problem("busy");
    }
}
