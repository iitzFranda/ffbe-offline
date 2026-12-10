package com.exvius.local;

import android.content.Context;
import android.net.Uri;
import android.util.Log;
import android.webkit.WebView;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/** Displays the offline save's Lapis balance inside the original shop WebView. */
public final class LocalLapisBalance {
    private static final String PATH = "/lapisProd/app/php/web/statics/lapis_possessions.php";
    private static final String LANGUAGE_KEY = "keylocalization_language";

    private LocalLapisBalance() {}

    public static boolean show(WebView view, String address) {
        Uri uri = Uri.parse(address);
        String path = uri.getPath();
        if (!("http".equals(uri.getScheme()) || "https".equals(uri.getScheme()))
                || !"v900-lapis.gumi.sg".equals(uri.getAuthority())
                || !(PATH.equals(path) || ("/lapisProd/app<WEB>" + PATH).equals(path))) {
            return false;
        }
        Context context = view.getContext();
        boolean chinese = "LANGUAGE_SIMPLIFIED_CHINESE".equals(
                SaveSlots.gamePreferences(context, LANGUAGE_KEY).getString(LANGUAGE_KEY, ""));
        int slot = SaveSlots.active();
        new Thread(() -> {
            String page = render(context, slot, chinese);
            view.post(() -> view.loadDataWithBaseURL(null, page, "text/html", "UTF-8", null));
        }, "ExviusLapisBalance").start();
        return true;
    }

    private static String render(Context context, int slot, boolean chinese) {
        String label = chinese ? "持有宝石" : "Lapis Held";
        String balance;
        try {
            byte[] save = SaveSlots.bytes(SaveSlots.campaign(context, slot));
            if (save == null) throw new IOException("No saved campaign");
            JSONObject currencies = new JSONObject(new String(save, StandardCharsets.UTF_8)).getJSONObject("currencies");
            long total = Math.addExact(currencies.getLong("lapis_free"), currencies.getLong("lapis_paid"));
            balance = String.format(Locale.ROOT, "%,d", total);
            if (chinese) balance += "个";
        } catch (IOException | JSONException | ArithmeticException error) {
            Log.w("ExviusLocal", "Could not read the saved Lapis balance");
            balance = chinese ? "无法读取宝石余额。" : "Lapis balance unavailable.";
        }
        return "<!doctype html><html lang=\"" + (chinese ? "zh-CN" : "en") + "\"><meta charset=\"UTF-8\">"
                + "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                + "<style>body{background:#101e39;color:#f2f5ff;margin:0;padding:16px;font:16px sans-serif}"
                + "dl{margin:0;padding:16px;border:1px solid #35567b;border-radius:6px}"
                + "dt{color:#d9e9ff}dd{margin:8px 0 0;font-size:24px;font-variant-numeric:tabular-nums}</style>"
                + "<dl><dt>" + label + "</dt><dd>" + balance + "</dd></dl></html>";
    }
}
