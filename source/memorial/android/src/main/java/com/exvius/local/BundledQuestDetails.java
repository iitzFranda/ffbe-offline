package com.exvius.local;

import android.net.Uri;
import android.text.TextUtils;
import android.util.Log;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONException;
import org.json.JSONObject;

/** Supplies the special quest page from the bundled offline text. */
public final class BundledQuestDetails {
    private static final String PATH = "/lapisProd/app/php/web/statics/spChallenge.php";
    private static final String KEY = "MST_SPCHALLENGE_";
    private static JSONObject catalog;

    private BundledQuestDetails() {}

    public static WebResourceResponse intercept(WebView view, String address) {
        Uri uri = Uri.parse(address);
        String path = uri.getPath();
        if (!"https".equals(uri.getScheme()) || !"v900-lapis.gumi.sg".equals(uri.getAuthority())
                || !(PATH.equals(path) || ("//en<WEB>" + PATH).equals(path))) return null;

        String id = uri.getQueryParameter("cid");
        boolean chinese = "1".equals(uri.getQueryParameter("zh"));
        if (id == null || !id.matches("[0-9]{1,10}")) return null;

        String content = "";
        try {
            JSONObject data = readCatalog(view);
            JSONObject english = data.getJSONObject("en");
            JSONObject localized = chinese ? data.getJSONObject("zh-CN") : english;
            String title = lookup(localized, english, KEY + "NAME_" + id);
            String description = lookup(localized, english, KEY + "DES_" + id);
            String guide = lookup(localized, english, KEY + "SYS_DES_" + id);
            if (!title.isEmpty()) content = "<h1>" + TextUtils.htmlEncode(title) + "</h1>";
            if (!description.isEmpty() && (!chinese || (!description.equals(title) && !"N/A".equals(description)))) {
                content += "<p>" + format(description) + "</p>";
            }
            if (!guide.isEmpty() && !guide.equals(description)
                    && (!chinese || (!guide.equals(title) && !"N/A".equals(guide)))) {
                content += "<p>" + format(guide) + "</p>";
            }
        } catch (IOException | JSONException error) {
            Log.e("ExviusLocal", "Could not load bundled quest details", error);
        }
        if (content.isEmpty()) content = chinese
                ? "<p>暂无该任务的离线说明。</p>" : "<p>Quest details are unavailable offline.</p>";

        String html = "<!doctype html><html lang=\"" + (chinese ? "zh-CN" : "en") + "\">"
                + "<meta charset=\"UTF-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                + "<style>body{margin:0;padding:16px;background:#101e39;color:#f2f5ff;"
                + "font:16px/1.55 sans-serif}h1{font-size:20px;margin:0;color:#d9e9ff}"
                + "p{overflow-wrap:break-word}span{color:#a8daff}</style><body>" + content + "</body></html>";
        return new WebResourceResponse("text/html", "UTF-8",
                new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8)));
    }

    private static String lookup(JSONObject localized, JSONObject english, String key) {
        return localized.optString(key, english.optString(key));
    }

    private static String format(String value) {
        // Only these fixed, attribute-free tags can become markup.
        return TextUtils.htmlEncode(value.replaceAll("(?i)</?font(?: [^<>]*)?>", ""))
                .replace("&lt;br&gt;", "<br>")
                .replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
                .replace("&lt;span&gt;", "<span>").replace("&lt;/span&gt;", "</span>");
    }

    private static synchronized JSONObject readCatalog(WebView view) throws IOException, JSONException {
        if (catalog == null) {
            try (InputStream input = view.getContext().getAssets().open("quest-details.json")) {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                byte[] buffer = new byte[8192];
                int count;
                while ((count = input.read(buffer)) != -1) bytes.write(buffer, 0, count);
                catalog = new JSONObject(bytes.toString("UTF-8"));
            }
        }
        return catalog;
    }
}
