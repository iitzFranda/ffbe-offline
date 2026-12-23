package com.exvius.local;

import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/** Compare-and-swap for one active campaign. No preference, authentication or slot files are replaced. */
final class EditorStore {
    static final int MAX_SIZE = 64 * 1024 * 1024;
    static final class Problem extends IOException {
        final String code;
        Problem(String code) { super(code); this.code = code; }
    }
    interface Handoff { void stop() throws IOException; }
    final int slot;
    final File campaign, backup;
    final byte[] original;
    final String token;

    EditorStore(int slot, File campaign, File backups) throws IOException {
        if (slot < 1 || slot > 10) throw new Problem("missing");
        this.slot = slot;
        this.campaign = campaign;
        this.backup = new File(backups, "slot-" + slot + ".undo");
        original = readCurrent();
        token = revision(original);
    }

    private byte[] readCurrent() throws IOException {
        if (!campaign.isFile() || campaign.length() == 0) throw new Problem("missing");
        if (campaign.length() > MAX_SIZE) throw new Problem("invalid");
        if (new File(campaign + ".tmp").exists() || new File(campaign + ".new").exists()
                || new File(campaign + ".bak").exists()) throw new Problem("busy");
        return Files.readAllBytes(campaign.toPath());
    }

    private String revision(byte[] bytes) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(bytes);
            StringBuilder result = new StringBuilder().append(slot).append(':');
            for (byte value : hash) {
                result.append(Character.forDigit((value >>> 4) & 15, 16));
                result.append(Character.forDigit(value & 15, 16));
            }
            return result.toString();
        } catch (NoSuchAlgorithmException impossible) { throw new AssertionError(impossible); }
    }

    void check(String expected) throws Problem {
        if (!token.equals(expected)) throw new Problem("stale");
    }

    boolean canUndo() {
        try (DataInputStream stream = new DataInputStream(new FileInputStream(backup))) {
            return token.equals(stream.readUTF());
        } catch (IOException absent) { return false; }
    }

    byte[] previous() throws IOException {
        if (!canUndo()) throw new Problem("stale");
        try (DataInputStream stream = new DataInputStream(new FileInputStream(backup))) {
            check(stream.readUTF());
            String hash = stream.readUTF();
            int length = stream.readInt();
            if (length < 1 || length > MAX_SIZE) throw new Problem("invalid");
            byte[] old = new byte[length];
            stream.readFully(old);
            if (stream.read() != -1 || !revision(old).equals(hash)) throw new Problem("invalid");
            return old;
        }
    }

    private static void replace(File source, File target) throws IOException {
        Files.move(source.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    }

    /** Caller holds the cross-process gate throughout, including the final check after engine exit. */
    String commit(String expected, byte[] next, boolean undo, Handoff handoff) throws IOException {
        check(expected);
        if (next.length == 0 || next.length > MAX_SIZE || Arrays.equals(original, next))
            throw new Problem("invalid");
        String result = revision(next);
        File dir = backup.getParentFile();
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot prepare backup");
        // Both files live on the same private filesystem. Never put temp files inside a save slot.
        File tempSave = new File(dir, "campaign.pending");
        File tempUndo = new File(dir, "backup.pending");
        try {
            try (FileOutputStream out = new FileOutputStream(tempSave)) {
                out.write(next);
                out.getFD().sync();
            }
            if (!undo) {
                try (FileOutputStream file = new FileOutputStream(tempUndo);
                     DataOutputStream out = new DataOutputStream(file)) {
                    out.writeUTF(result);
                    out.writeUTF(token);
                    out.writeInt(original.length);
                    out.write(original);
                    out.flush();
                    file.getFD().sync();
                }
            }
            check(revision(readCurrent()));
            handoff.stop();
            check(revision(readCurrent()));
            if (!undo) replace(tempUndo, backup);
            replace(tempSave, campaign);
            if (undo) backup.delete();
            return result;
        } finally {
            tempSave.delete();
            tempUndo.delete();
        }
    }
}
