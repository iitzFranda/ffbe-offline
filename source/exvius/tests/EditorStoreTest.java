package com.exvius.local;

import java.io.*;
import java.nio.file.*;
import java.util.Arrays;
import org.json.JSONObject;

/** JVM checks use synthetic saves only. Run via test_editor_link.py. */
public final class EditorStoreTest {
    interface Action { void run() throws Exception; }
    static void reject(Action a) throws Exception {
        try { a.run(); throw new AssertionError("Unsafe update accepted"); }
        catch (IOException expected) { }
    }

    public static void main(String[] args) throws Exception {
        Path home = Paths.get(args[0]);
        byte[] initial = Files.readAllBytes(home.resolve("input.json"));
        EditorCampaign.Rules rules = new EditorCampaign.Rules(
                Files.newInputStream(home.resolve("limits.tsv")), Files.newInputStream(home.resolve("levels.tsv")));
        JSONObject changes = new JSONObject(new String(Files.readAllBytes(home.resolve("changes.json")), "UTF-8"));
        EditorCampaign campaign = new EditorCampaign(initial);
        byte[] view = campaign.preview();
        Files.write(home.resolve("projection.json"), view);
        byte[] edited = campaign.apply(changes, rules);
        Files.write(home.resolve("output.json"), edited);
        JSONObject points = new JSONObject(new String(Files.readAllBytes(home.resolve("material-changes.json")), "UTF-8"));
        byte[] onlyMaterials = new EditorCampaign(initial).apply(points, rules);
        Files.write(home.resolve("material-result.json"), onlyMaterials);
        Files.write(home.resolve("material-preview.json"), new EditorCampaign(onlyMaterials).preview());
        byte[] populated = Files.readAllBytes(home.resolve("populated.json"));
        EditorCampaign withBanks = new EditorCampaign(populated);
        JSONObject publicBank = new JSONObject(new String(withBanks.preview(), "UTF-8")).getJSONObject("common_points");
        assert publicBank.length() == 1 && publicBank.getInt("jWS57HG3") == 321;
        Files.write(home.resolve("zeroed.json"), withBanks.apply(new JSONObject().put("points/jWS57HG3", 0), rules));
        for (String key : new String[]{"points/0/jWS57HG3", "points/LD4UJaf0/x", "points/nonexistent",
                "points/1", "points/", "points/../0", "points/roster", "points/stat_pots", "points/lb_exp"})
            reject(() -> new EditorCampaign(initial).apply(new JSONObject().put(key, 5), rules));
        for (Object invalid : new Object[]{-1, 2147483648L, "10", 1.5, JSONObject.NULL, true})
            reject(() -> new EditorCampaign(initial).apply(new JSONObject().put("points/jWS57HG3", invalid), rules));
        for (String change : new String[]{"{}", "{\"lapis_paid\":2}", "{\"progress\":1}", "{\"gil\":-1}",
                "{\"gil\":\"88\"}", "{\"lapis_free\":2147483647}", "{\"10/10003\":999}", "{\"10/10001\":0}",
                "{\"10/999999\":2}", "{\"20/101000100\":2}", "{\"21/302000100\":2}",
                "{\"22/504010010\":0}", "{\"20/101000100\":99999}", "{\"55/180\":5}",
                "{\"20/987654321\":5}", "{\"gil\":2,\"auth\":0}"}) {
            reject(() -> new EditorCampaign(initial).apply(new JSONObject(change), rules));
        }
        Path game = home.resolve("campaign.json");
        File backups = home.resolve("backups").toFile();
        Files.write(game, initial);
        EditorStore a = new EditorStore(1, game.toFile(), backups);
        EditorStore b = new EditorStore(2, game.toFile(), backups);
        assert !a.canUndo();
        reject(() -> b.commit(a.token, edited, false, () -> {}));
        reject(() -> a.commit(a.token, edited, false, () -> { throw new IOException("Busy"); }));
        assert Arrays.equals(initial, Files.readAllBytes(game));
        byte[] concurrent = "newer progress".getBytes("UTF-8");
        reject(() -> a.commit(a.token, edited, false, () -> Files.write(game, concurrent)));
        assert Arrays.equals(concurrent, Files.readAllBytes(game));
        Files.write(game, initial);
        String receipt = a.commit(a.token, edited, false, () -> {});
        EditorStore after = new EditorStore(1, game.toFile(), backups);
        assert after.token.equals(receipt) && after.canUndo();
        assert Arrays.equals(edited, after.original);
        assert Arrays.equals(initial, after.previous());
        reject(() -> after.check(a.token));
        Files.write(game, concurrent);
        assert !new EditorStore(1, game.toFile(), backups).canUndo();
        reject(() -> after.commit(receipt, initial, true, () -> {}));
        assert Arrays.equals(concurrent, Files.readAllBytes(game));
        Files.write(game, edited);
        after.commit(receipt, after.previous(), true, () -> {});
        assert Arrays.equals(initial, Files.readAllBytes(game));
        assert !new EditorStore(1, game.toFile(), backups).canUndo();
        a.commit(a.token, edited, false, () -> {});
        byte[] corrupted = Files.readAllBytes(after.backup.toPath());
        corrupted[corrupted.length - 1] ^= 1;
        Files.write(after.backup.toPath(), corrupted);
        reject(() -> after.previous());
        assert Arrays.equals(edited, Files.readAllBytes(game));
        System.out.println("Slot, ranges, concurrent save, interruption, restore and corruption checks passed.");
    }
}
