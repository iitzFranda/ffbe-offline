package com.exvius.local;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Looper;
import android.util.Log;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.json.JSONArray;
import org.json.JSONObject;

final class RaidRanking {
    private static final String URL_STRING = "https://ffbeoffline.space/api/raid-ranking";
    private static final ScheduledExecutorService io = Executors.newSingleThreadScheduledExecutor();
    private static final LinkedHashMap<String, JSONObject> pending = new LinkedHashMap<>();
    private static final LinkedHashMap<String, JSONObject> boards = new LinkedHashMap<>();
    private static boolean scheduled;

    private static final class HttpFailure extends java.io.IOException {
        final int status;
        HttpFailure(int code) { super("Raid ranking HTTP " + code); status=code; }
    }

    private static synchronized String credential(Context ctx, String user) throws Exception {
        SharedPreferences prefs = ctx.getSharedPreferences("raid-ranking", Context.MODE_PRIVATE);
        String key = "credential/" + user;
        String token = prefs.getString(key, null);
        if (token == null) {
            token = UUID.randomUUID().toString();
            if (!prefs.edit().putString(key, token).commit()) throw new java.io.IOException("Credential save failed");
        }
        return token;
    }

    private static JSONObject request(Context ctx, String user, JSONObject match) throws Exception {
        HttpURLConnection http = (HttpURLConnection)new URL(URL_STRING).openConnection();
        try {
            http.setConnectTimeout(3500);
            http.setReadTimeout(5000);
            http.setInstanceFollowRedirects(false);
            http.setRequestProperty("Authorization", "Bearer " + credential(ctx,user));
            if (match != null) {
                http.setRequestMethod("POST");
                http.setDoOutput(true);
                http.setRequestProperty("Content-Type","application/json");
                byte[] body = match.toString().getBytes(StandardCharsets.UTF_8);
                http.setFixedLengthStreamingMode(body.length);
                try (OutputStream out = http.getOutputStream()) { out.write(body); }
            }
            int code = http.getResponseCode();
            if (code < 200 || code >= 300) throw new HttpFailure(code);
            try (InputStream in = http.getInputStream()) {
                return new JSONObject(new String(SaveSlots.read(in, 256 * 1024),StandardCharsets.UTF_8));
            }
        } finally { http.disconnect(); }
    }

    static synchronized boolean submit(Context ctx, String committed) {
        try {
            JSONArray rows = new JSONArray(committed);
            for (int i=0; i<rows.length(); i++) {
                JSONObject row = rows.getJSONObject(i);
                String id = row.getString("matchId");
                if (!acknowledged(ctx,id) && !ctx.getSharedPreferences("raid-ranking",Context.MODE_PRIVATE).contains("rejected/"+id))
                    pending.put(id,row);
            }
            if (!scheduled && !pending.isEmpty()) {
                scheduled = true;
                io.execute(() -> drain(ctx));
            }
            return true;
        } catch (Exception e) { Log.w("RaidRanking","Could not read committed matches",e); return false; }
    }

    static boolean acknowledged(Context ctx, String id) {
        return ctx.getSharedPreferences("raid-ranking",Context.MODE_PRIVATE).getBoolean("ack/" + id,false);
    }

    private static void drain(Context ctx) {
        while (true) {
            JSONObject match;
            synchronized (RaidRanking.class) {
                if (pending.isEmpty()) { scheduled=false; return; }
                match=pending.values().iterator().next();
            }
            try {
                String user=match.getString("userId");
                String id=match.getString("matchId");
                JSONObject reply=request(ctx,user,match);
                if (!id.equals(reply.getString("matchId"))) throw new java.io.IOException("Match acknowledgement mismatch");
                if (!ctx.getSharedPreferences("raid-ranking",Context.MODE_PRIVATE).edit().putBoolean("ack/"+id,true).commit())
                    throw new java.io.IOException("Match acknowledgement save failed");
                synchronized (RaidRanking.class) { pending.remove(id); }
                refresh(ctx,user);
            } catch (Exception e) {
                if (e instanceof HttpFailure) {
                    int status=((HttpFailure)e).status;
                    if (status==400 || status==410 || status==422) {
                        String id=match.optString("matchId");
                        ctx.getSharedPreferences("raid-ranking",Context.MODE_PRIVATE).edit().putInt("rejected/"+id,status).apply();
                        synchronized (RaidRanking.class) { pending.remove(id); }
                        Log.w("RaidRanking","Match retained locally after HTTP " + status);
                        continue;
                    }
                }
                Log.w("RaidRanking","Match retained for retry",e);
                io.schedule(() -> drain(ctx),60,TimeUnit.SECONDS);
                return;
            }
        }
    }

    private static void refresh(Context ctx,String user) {
        try {
            JSONObject board=request(ctx,user,null);
            synchronized(RaidRanking.class) { boards.put(user,board); }
        } catch(Exception e) { Log.w("RaidRanking","Standings unavailable",e); }
    }

    static String board(Context ctx,String user) {
        if (Looper.myLooper() == Looper.getMainLooper()) io.execute(() -> refresh(ctx,user));
        else refresh(ctx,user);
        synchronized(RaidRanking.class) {
            JSONObject board=boards.get(user);
            return board == null ? "" : board.toString();
        }
    }
}
