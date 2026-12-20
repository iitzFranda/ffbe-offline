package com.exvius.local;

import java.io.BufferedInputStream;
import java.io.Closeable;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Read a full or incremental bundle in manifest order. Never use a ZIP name as a path. */
final class OfflineBundle implements Closeable {
    static final class Problem extends IOException {
        Problem(String message) { super(message); }
        Problem(String message, Throwable cause) { super(message, cause); }
    }

    interface Progress {
        void bytes(long count);
    }

    private final ZipInputStream zip;
    private final String prefix;
    private final File staging;
    private final byte[] buffer = new byte[262144];
    private ZipEntry entry;

    OfflineBundle(InputStream input, long revision, File staging) throws IOException {
        if (input == null) throw new Problem("无法打开资源包。请重新选择本地文件。");
        this.zip = new ZipInputStream(new BufferedInputStream(input, buffer.length));
        this.prefix = "r" + revision + "/";
        this.staging = staging;
    }

    // Missing entries are allowed only for packs already present on the device.
    File stage(String id, long size, String sha256, boolean installed, Progress progress) throws Exception {
        if (entry == null) entry = zip.getNextEntry();
        if (entry == null || !entry.getName().equals(prefix + id + ".zip")) {
            if (installed) return null;
            throw new Problem("资源包版本不符或缺少分包。请确认版本，首次安装请选择完整包。");
        }
        if (entry.getMethod() != ZipEntry.STORED || entry.getSize() != size || entry.getCompressedSize() != size)
            throw new Problem("资源包格式或大小不符。请直接选择原始整合包。");

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long read = 0, reported = 0;
        try (FileOutputStream output = installed ? null : new FileOutputStream(staging)) {
            int count;
            while ((count = zip.read(buffer)) != -1) {
                read += count;
                if (read > size) throw new Problem("资源分包超出预期大小。");
                if (!installed) {
                    digest.update(buffer, 0, count);
                    output.write(buffer, 0, count);
                }
                if (read - reported >= 8388608 || read == size) {
                    reported = read;
                    progress.bytes(read);
                }
            }
        }
        entry = null;
        if (read != size) throw new Problem("资源包不完整。请检查文件是否传输完毕。");
        if (installed) return null;
        StringBuilder hash = new StringBuilder(64);
        for (byte b : digest.digest()) hash.append(String.format("%02x", b & 255));
        if (!sha256.equals(hash.toString()))
            throw new Problem("资源分包校验失败。请重新传输资源包。");
        return staging;
    }

    void finish() throws IOException {
        if (entry != null || zip.getNextEntry() != null)
            throw new Problem("资源包包含未识别的分包。请选择匹配的原始整合包。");
    }

    @Override public void close() throws IOException {
        try {
            zip.close();
        } finally {
            if (staging.exists()) staging.delete();
        }
    }
}
