package com.exvius.local;

import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

public final class SlotLabelTest {
    static byte[] campaign(String handle, boolean named) {
        String progress = named ? "{\"switches\":{\"10\":[55]}}" : "{}";
        return ("{\"identity\":{\"handle_name\":\"" + handle + "\"},\"progress\":" + progress + "}")
            .getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        String cn = "新存档", en = "New save";
        assert SaveSlots.campaignLabel(null, true, cn).equals(cn);
        assert SaveSlots.playerName(null).equals(en);
        assert SaveSlots.campaignLabel(campaign("", false), false, cn).equals(cn);
        assert SaveSlots.campaignLabel(campaign("Rain", false), true, cn).equals(cn);
        assert SaveSlots.campaignLabel(campaign("Rain", false), true, en).equals(en);
        assert SaveSlots.campaignLabel(campaign("Rain", true), true, cn).equals("Rain");
        assert SaveSlots.campaignLabel(campaign("Rain", false), false, cn).equals("Rain");
        assert SaveSlots.playerName(campaign("Rain", false)).equals("Rain");
        assert SaveSlots.campaignLabel(campaign("New save", true), true, cn).equals(en);
        assert SaveSlots.campaignLabel(campaign("甲A-17", true), true, cn).equals("甲A-17");

        for (String label : new String[] { en, "Rain", "Slot 2", "甲A-17" }) {
            JSONObject renamed = new JSONObject().put("id", 2).put("label", label)
                .put("awaiting_name", true).put("renamed", true);
            String original = renamed.toString();
            assert SaveSlots.profileName(null, renamed, cn).equals(label);
            assert SaveSlots.profileName(null, renamed).equals(label);
            assert original.equals(renamed.toString());
        }
    }
}
