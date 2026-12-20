package com.exvius.local;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.Properties;

/** Checks for and applies updates before entering the game. */
public final class DataDownloadActivity extends Activity implements DataUpdates.Progress {
    private static final int PICK_BUNDLE = 54;
    private TextView status;
    private ProgressBar progress;
    private Button retry, playOffline, importFile, download;
    private boolean repairAssets;
    private boolean appReady, resumed, installerPrompted;
    private boolean awaitingInstallerPermission;
    private volatile int displayAttempt;
    private boolean storyPatchChecked, storyPatchInstalling;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        installerPrompted = state != null && state.getBoolean("installerPrompted");
        awaitingInstallerPermission = state != null && state.getBoolean("awaitingInstallerPermission");
        if (DataUpdates.gameOpened()) {
            if (DataUpdates.ready(this)) openGame();
            else {
                showDownloadPage();
                status.setText("Fully close Exvius and reopen it to finish installing game data.");
                progress.setIndeterminate(false);
            }
            return;
        }
        repairAssets = DataUpdates.clientAssetsMissing(this);
        showDownloadPage();
        if (DataUpdates.ready(this)) status.setText("正在检查游戏资源……");
        DataUpdates.prepare(this, this, repairAssets);
    }

    private void showDownloadPage() {
        if (status != null) return;
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setGravity(Gravity.CENTER);
        page.setBackgroundColor(0xff0c1930);
        int padding = (int) (24 * getResources().getDisplayMetrics().density);
        page.setPadding(padding, padding, padding, padding);
        TextView title = new TextView(this);
        title.setText("Exvius Offline");
        title.setTextColor(0xfff4f8ff);
        title.setTextSize(28);
        title.setGravity(Gravity.CENTER);
        page.addView(title);
        status = new TextView(this);
        status.setText("正在准备游戏资源……");
        status.setTextColor(0xffcddcf3);
        status.setTextSize(16);
        status.setLineSpacing(0, 1.2f);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, padding, 0, padding);
        page.addView(status);
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(1000);
        progress.setProgressTintList(ColorStateList.valueOf(0xff79dcff));
        page.addView(progress, new LinearLayout.LayoutParams(-1, -2));
        importFile = new Button(this);
        importFile.setText("从本地导入资源");
        importFile.setTextColor(0xff082342);
        importFile.setBackgroundTintList(ColorStateList.valueOf(0xff79dcff));
        importFile.setVisibility(View.GONE);
        importFile.setOnClickListener(view -> {
            Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("*/*")
                .putExtra(Intent.EXTRA_LOCAL_ONLY, true);
            try {
                startActivityForResult(picker, PICK_BUNDLE);
            } catch (ActivityNotFoundException error) {
                chooseSource("未找到系统文件选择器，请启用系统文件应用。");
            }
        });
        page.addView(importFile);
        download = new Button(this);
        download.setTextColor(0xfff4f8ff);
        download.setBackgroundTintList(ColorStateList.valueOf(0xff243c5b));
        download.setVisibility(View.GONE);
        download.setOnClickListener(view -> {
            startSetup("正在检查游戏资源……");
            DataUpdates.retry(this, this, repairAssets);
        });
        page.addView(download);
        retry = new Button(this);
        retry.setText("Retry");
        retry.setVisibility(View.GONE);
        retry.setOnClickListener(view -> {
            if (appReady) {
                requestInstall();
                return;
            }
            displayAttempt++;
            retry.setVisibility(View.GONE);
            playOffline.setVisibility(View.GONE);
            status.setText("Checking for game data...");
            DataUpdates.retry(this, this, repairAssets);
        });
        page.addView(retry);
        playOffline = new Button(this);
        playOffline.setText("Play offline");
        playOffline.setVisibility(View.GONE);
        playOffline.setOnClickListener(view -> {
            if (!repairAssets && DataUpdates.ready(this)) openGame();
        });
        page.addView(playOffline);
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(page);
        setContentView(scroll);
    }

    @Override public void chooseSource(String message) {
        int attempt = displayAttempt;
        runOnUiThread(() -> {
            if (!showingAttempt(attempt)) return;
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            status.setText(message);
            progress.setVisibility(View.GONE);
            retry.setVisibility(View.GONE);
            playOffline.setVisibility(View.GONE);
            download.setText(DataUpdates.downloadLabel(this, repairAssets));
            importFile.setVisibility(View.VISIBLE);
            download.setVisibility(View.VISIBLE);
        });
    }

    private void startSetup(String message) {
        displayAttempt++;
        status.setText(message);
        importFile.setVisibility(View.GONE);
        download.setVisibility(View.GONE);
        retry.setVisibility(View.GONE);
        progress.setVisibility(View.VISIBLE);
        progress.setIndeterminate(true);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != PICK_BUNDLE || result != RESULT_OK) return;
        Uri uri = data == null ? null : data.getData();
        if (uri == null || !"content".equals(uri.getScheme())) {
            chooseSource("无法读取所选文件。请使用系统文件选择器。");
            return;
        }
        startSetup("正在打开本地资源包……");
        DataUpdates.importBundle(this, this, repairAssets, uri);
    }

    private void openGame() {
        if (storyPatchInstalling) return;
        if (!storyPatchChecked) {
            try {
                Properties patch = BundledStoryPatch.metadata(this);
                if (patch != null && !DataUpdates.gameOpened()) {
                    storyPatchInstalling = true;
                    showDownloadPage();
                    status.setText("正在应用简中剧情补丁……");
                    progress.setIndeterminate(true);
                    retry.setVisibility(View.GONE);
                    playOffline.setVisibility(View.GONE);
                    new Thread(() -> installStoryPatch(patch), "ExviusStoryPatch").start();
                    return;
                }
                storyPatchChecked = true;
            } catch (Exception error) {
                storyPatchFailed(error);
                return;
            }
        }
        try {
            GameAssets.attach(getApplicationContext());
        } catch (IllegalStateException error) {
            android.util.Log.e("ExviusUpdates", "Could not open downloaded client assets", error);
            repairAssets = true;
            showDownloadPage();
            if (DataUpdates.hasBundledManifest(this))
                chooseSource("无法打开游戏资源。请导入完整包或联网修复。");
            else failed("The game assets could not be opened. Connect to the internet and tap Retry to repair them.");
            return;
        }
        Intent game = new Intent();
        game.setClassName(getPackageName(), "com.square_enix.android_googleplay.FFBEWW.Lapis");
        startActivity(game);
        finish();
    }

    private void installStoryPatch(Properties patch) {
        try {
            BundledStoryPatch.install(getApplicationContext(), patch);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                storyPatchInstalling = false;
                storyPatchChecked = true;
                openGame();
            });
        } catch (Exception error) {
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) storyPatchFailed(error);
            });
        }
    }

    private void storyPatchFailed(Exception error) {
        storyPatchInstalling = false;
        Log.e("ExviusStoryPatch", "Could not apply the bundled story data", error);
        showDownloadPage();
        failed("简中剧情补丁安装失败。请检查剩余空间后重试。");
    }
    @Override public void onDestroy() {
        DataUpdates.detach(this);
        super.onDestroy();
    }
    @Override public void onResume() {
        super.onResume();
        resumed = true;
        promptForInstall();
    }
    @Override public void onPause() {
        resumed = false;
        super.onPause();
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        state.putBoolean("installerPrompted", installerPrompted);
        state.putBoolean("awaitingInstallerPermission", awaitingInstallerPermission);
        super.onSaveInstanceState(state);
    }

    private void promptForInstall() {
        if (!appReady || !resumed || isFinishing() || isDestroyed()) return;
        if (awaitingInstallerPermission) {
            awaitingInstallerPermission = false;
            if (android.os.Build.VERSION.SDK_INT >= 26 && getPackageManager().canRequestPackageInstalls())
                requestInstall();
            return;
        }
        if (installerPrompted) return;
        requestInstall();
    }
    private void requestInstall() {
        installerPrompted = true;
        try {
            awaitingInstallerPermission = DataUpdates.openInstaller(this);
        } catch (Exception error) {
            failed("Android could not open the app installer. Please retry.");
        }
    }
    private void showOfflineOption() {
        playOffline.setVisibility(!repairAssets && DataUpdates.ready(this) ? View.VISIBLE : View.GONE);
    }
    private boolean showingAttempt(int attempt) {
        return !isFinishing() && !isDestroyed() && attempt == displayAttempt;
    }

    @Override public void update(String message, long done, long total, boolean retryAvailable) {
        int attempt = displayAttempt;
        runOnUiThread(() -> {
            if (!showingAttempt(attempt)) return;
            status.setText(message);
            retry.setVisibility(retryAvailable ? View.VISIBLE : View.GONE);
            progress.setIndeterminate(total <= 0);
            if (total > 0) progress.setProgress((int) Math.min(1000, done * 1000 / total));
        });
    }
    @Override public void complete() {
        int attempt = displayAttempt;
        runOnUiThread(() -> { if (showingAttempt(attempt)) openGame(); });
    }
    @Override public void appReady() {
        int attempt = displayAttempt;
        runOnUiThread(() -> {
            if (!showingAttempt(attempt)) return;
            appReady = true;
            status.setText("App update ready. Install it, then reopen Exvius.");
            progress.setIndeterminate(false);
            retry.setText("Install app update");
            retry.setVisibility(View.VISIBLE);
            showOfflineOption();
            promptForInstall();
        });
    }
    @Override public void failed(String message) {
        int attempt = displayAttempt;
        runOnUiThread(() -> {
            if (!showingAttempt(attempt)) return;
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            if (!storyPatchInstalling && !DataUpdates.ready(this) && !DataUpdates.gameOpened() &&
                    DataUpdates.hasBundledManifest(this)) {
                chooseSource(message);
                return;
            }
            appReady = false;
            status.setText(message);
            progress.setIndeterminate(false);
            retry.setText("重试");
            retry.setVisibility(View.VISIBLE);
            showOfflineOption();
        });
    }
}
