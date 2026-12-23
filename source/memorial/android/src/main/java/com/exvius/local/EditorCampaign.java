package com.exvius.local;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** r54's local editor protocol only accepts numeric deltas. The game owns the original document. */
final class EditorCampaign {
    static final int MAX_CHANGES = 1024;
    // Same order as POINT_TOKENS in exvius_actions_shops.py. Never accept an arbitrary
    // JSON path, a unit-series bank or a unit instance through this namespace.
    private static final String[] POINT_TOKENS = {
        "XeRVw3s2", "jWS57HG3", "LD4UJaf0", "ui34MYgo", "5sNq90o6", "0xgsDY9E", "VSL4Wj9z",
        "y7Z5AmhC", "h5s68EtJ", "eu2DXK4I", "8RUQtk4i", "8cj19yhb", "rjK5oB1H", "16NCtrGw"
    };
    final JSONObject root;
    private final JSONObject wallet, inventory;
    private final JSONArray roster;

    EditorCampaign(byte[] bytes) throws JSONException, IOException {
        root = new JSONObject(new String(bytes, StandardCharsets.UTF_8));
        if (!(root.get("version") instanceof Number)) throw new IOException("Unknown save version");
        for (String name : new String[]{"meta", "identity", "rank", "party", "progress"}) root.getJSONObject(name);
        wallet = root.getJSONObject("currencies");
        inventory = root.getJSONObject("inventory");
        roster = root.getJSONArray("roster");
        if (!wallet.has("lapis_free")) throw new IOException("No wallet");
    }

    private static JSONObject take(JSONObject row, String... names) throws JSONException {
        JSONObject fields = new JSONObject();
        for (String name : names) if (!row.isNull(name)) fields.put(name, row.get(name));
        return fields;
    }

    private static JSONArray rows(JSONObject row, String key) throws JSONException {
        return row.isNull(key) ? new JSONArray() : row.getJSONArray(key);
    }

    private JSONObject commonPoints(boolean create) throws JSONException {
        JSONObject node = root;
        for (String key : new String[]{"exvius_unit_points", "banks", "0"}) {
            if (!node.has(key)) {
                if (!create) return new JSONObject();
                node.put(key, new JSONObject());
            }
            node = node.getJSONObject(key);
        }
        return node;
    }

    private void setPoints(String token, int value) throws IOException, JSONException {
        if (!Arrays.asList(POINT_TOKENS).contains(token)) throw new IOException("Unknown material");
        JSONObject bank = commonPoints(true);
        number(bank, token, 0);
        if (bank.opt(token) instanceof String) bank.put(token, Integer.toString(value));
        else bank.put(token, value);
    }

    /** Never expose auth, preferences, installation data, story progress or the save file itself. */
    byte[] preview() throws JSONException {
        JSONObject bag = new JSONObject();
        for (String group : new String[]{"items", "equipment", "carry_items"}) {
            JSONArray source = rows(inventory, group), result = new JSONArray();
            for (int i = 0; i < source.length(); i++)
                result.put(take(source.getJSONObject(i), "item_id", "item_type", "count"));
            bag.put(group, result);
        }
        JSONArray units = new JSONArray();
        for (int i = 0; i < roster.length(); i++)
            units.put(take(roster.getJSONObject(i), "instance_id", "master_id", "level",
                "equipment", "shift_equipment", "materia", "shift_materia"));
        return new JSONObject().put("identity", take(root.getJSONObject("identity"), "handle_name"))
            .put("rank", take(root.getJSONObject("rank"), "level"))
            .put("currencies", take(wallet, "lapis_free", "lapis_paid", "gil"))
            .put("common_points", take(commonPoints(false), POINT_TOKENS))
            .put("inventory", bag).put("roster", units).toString().getBytes(StandardCharsets.UTF_8);
    }

    static final class Rules {
        final Map<String, Integer> limits = new HashMap<>();
        final Map<String, int[]> levels = new HashMap<>();
        Rules(InputStream caps, InputStream xp) throws IOException {
            Map<String, int[]> curves = new HashMap<>();
            try (BufferedReader names = reader(caps); BufferedReader levelsFile = reader(xp)) {
                String line;
                while ((line = levelsFile.readLine()) != null) {
                    String[] fields = line.split("\t");
                    int[] curve = new int[fields.length];
                    for (int i = 1; i < fields.length; i++) {
                        curve[i] = Integer.parseInt(fields[i]);
                        if (curve[i] < curve[i-1]) throw new IOException("Bad experience");
                    }
                    curves.put(fields[0], curve);
                }
                while ((line = names.readLine()) != null) {
                    String[] fields = line.split("\t", -1);
                    String key = fields[0] + "/" + fields[1];
                    int limit = Integer.parseInt(fields[2]);
                    if (limit <= 0 || limits.put(key, limit) != null) throw new IOException("Bad limits");
                    if ("10".equals(fields[0])) {
                        int[] curve = curves.get(fields[3]);
                        if (curve == null || curve.length <= limit) throw new IOException("Bad level");
                        levels.put(fields[1], curve);
                    }
                }
            }
        }
        private static BufferedReader reader(InputStream in) {
            return new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
        }
    }

    private static int number(JSONObject row, String name, int fallback) throws JSONException, IOException {
        if (!row.has(name)) return fallback;
        Object v = row.get(name);
        if (v instanceof Integer || v instanceof Long || v instanceof String) {
            try {
                int value = Integer.parseInt(v.toString());
                if (value >= 0) return value;
            } catch (NumberFormatException ignored) { }
        }
        throw new IOException("Bad integer");
    }

    private static void add(Map<String, Integer> counts, String key, int count) {
        if (!key.endsWith("/0") && !key.endsWith("/")) {
            counts.put(key, Math.addExact(counts.getOrDefault(key, 0), count));
        }
    }

    private static Map<String, Integer> worn(JSONObject unit, String prefix) throws JSONException {
        Map<String, Integer> used = new HashMap<>();
        if (!unit.isNull(prefix + "equipment")) {
            JSONObject gear = unit.getJSONObject(prefix + "equipment");
            for (Iterator<String> keys = gear.keys(); keys.hasNext();)
                add(used, "21/" + gear.getString(keys.next()), 1);
        }
        JSONArray mat = rows(unit, prefix + "materia");
        for (int i = 0; i < mat.length(); i++) add(used, "22/" + mat.optString(i), 1);
        return used;
    }

    byte[] apply(JSONObject changes, Rules rules) throws IOException, JSONException {
        if (changes.length() < 1 || changes.length() > MAX_CHANGES) throw new IOException("Invalid batch");
        Map<String, Integer> floor = new HashMap<>();
        Map<String, JSONObject> entries = new HashMap<>();
        for (int i = 0; i < roster.length(); i++) {
            JSONObject unit = roster.getJSONObject(i);
            String id = unit.getString("instance_id");
            if (id.isEmpty() || entries.put("10/" + id, unit) != null) throw new IOException("Ambiguous unit");
            Map<String, Integer> used = worn(unit, "");
            worn(unit, "shift_").forEach((key, n) -> used.merge(key, n, Math::max));
            used.forEach((key, n) -> add(floor, key, n));
        }
        JSONArray carry = rows(inventory, "carry_items");
        for (int i = 0; i < carry.length(); i++) {
            JSONObject item = carry.getJSONObject(i);
            add(floor, "20/" + item.getString("item_id"), number(item, "count", 0));
        }
        for (String group : new String[]{"items", "equipment"}) {
            JSONArray list = rows(inventory, group);
            for (int i = 0; i < list.length(); i++) {
                JSONObject item = list.getJSONObject(i);
                int kind = "equipment".equals(group) ? 21 : item.optInt("item_type", -1);
                if ("items".equals(group) && kind != 20 && kind != 22 && kind != 23) continue;
                if (entries.put(kind + "/" + item.getString("item_id"), item) != null)
                    throw new IOException("Ambiguous item");
            }
        }
        for (Iterator<String> keys = changes.keys(); keys.hasNext();) {
            String key = keys.next();
            if (!(changes.get(key) instanceof Integer)) throw new IOException("Only integers allowed");
            int value = number(changes, key, -1);
            if (key.startsWith("points/")) {
                setPoints(key.substring(7), value);
                continue;
            }
            if ("lapis_free".equals(key) || "gil".equals(key)) {
                int paid = "lapis_free".equals(key) ? number(wallet, "lapis_paid", 0) : 0;
                if (value > Math.max(number(wallet, key, 0), Integer.MAX_VALUE - paid))
                    throw new IOException("Invalid balance");
                wallet.put(key, value);
                continue;
            }
            JSONObject row = entries.get(key);
            if (key.startsWith("10/")) {
                if (row == null) throw new IOException("Unit not owned");
                String master = row.getString("master_id");
                int cap = rules.limits.getOrDefault("10/" + master, 0), before = number(row, "level", 1);
                if (cap <= 1 || before < 1 || before > cap || value < 1 || value > cap || before == value)
                    throw new IOException("Invalid level");
                row.put("level", value).put("exp", 0).put("total_exp", rules.levels.get(master)[value]);
                continue;
            }
            Integer cap = rules.limits.get(key);
            if (cap == null || !key.matches("2[0-3]/[1-9][0-9]*")) throw new IOException("Unknown item");
            int min = floor.getOrDefault(key, 0);
            int current = row == null ? 0 : number(row, "count", 0);
            if (value < min || value > Math.max(current, cap)) throw new IOException("Invalid count");
            if (row == null) {
                if (value == 0) throw new IOException("Missing item");
                int kind = Integer.parseInt(key.substring(0, 2));
                String group = kind == 21 ? "equipment" : "items";
                if (inventory.isNull(group)) inventory.put(group, new JSONArray());
                row = new JSONObject().put("item_id", Integer.parseInt(key.substring(3)));
                if (kind != 21) row.put("item_type", kind);
                inventory.getJSONArray(group).put(row);
            }
            row.put("count", value);
        }
        return root.toString().getBytes(StandardCharsets.UTF_8);
    }
}
