package com.exvius.local;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.json.JSONObject;

/** Applies the optional, revision-specific Simplified Chinese story data before play. */
final class BundledStoryPatch {
    private static final String ARCHIVE = "story-preview.zip";
    private static final String METADATA = "story-preview.properties";

    private BundledStoryPatch() {}

    static Properties metadata(Context context) throws IOException {
        try (InputStream input = context.getAssets().open(METADATA)) {
            Properties properties = new Properties();
            properties.load(input);
            return properties;
        } catch (FileNotFoundException absent) {
            return null;
        }
    }

    static synchronized void install(Context context, Properties properties) throws Exception {
        File files = context.getFilesDir();
        File installed = new File(files, "exvius/data/installed.json");
        long installedAt = installed.lastModified();
        byte[] buffer = new byte[262144];
        ByteArrayOutputStream manifest = new ByteArrayOutputStream();
        try (InputStream input = new FileInputStream(installed)) {
            int count;
            while ((count = input.read(buffer)) != -1) manifest.write(buffer, 0, count);
        }
        long revision = new JSONObject(manifest.toString("UTF-8")).getLong("revision");
        if (revision != Long.parseLong(properties.getProperty("revision"))) {
            Log.i("ExviusStoryPatch", "Bundled story patch skipped for data revision " + revision);
            return;
        }
        String digest = properties.getProperty("sha256");
        String stamp = digest + ":" + installedAt;
        SharedPreferences state = context.getSharedPreferences("bundled_story_patch", Context.MODE_PRIVATE);
        if (stamp.equals(state.getString("installed", ""))) return;
        File archive = File.createTempFile("story-preview-", ".zip", context.getCacheDir());
        try {
            try (InputStream input = context.getAssets().open(ARCHIVE);
                 FileOutputStream output = new FileOutputStream(archive)) {
                int count;
                while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            }
            if (!DataPack.sha256(archive).equals(digest))
                throw new IOException("Bundled story archive checksum does not match");
            DataPack.extract(archive, files, Long.parseLong(properties.getProperty("unpackedSize")));
            if (!state.edit().putString("installed", stamp).commit())
                throw new IOException("Could not record the installed story patch");
            Log.i("ExviusStoryPatch", "Installed bundled story data for revision " + revision);
        } finally {
            if (!archive.delete()) Log.w("ExviusStoryPatch", "Could not remove temporary story archive");
        }
    }
}
