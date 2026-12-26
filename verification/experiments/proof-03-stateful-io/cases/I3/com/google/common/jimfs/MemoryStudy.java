package com.google.common.jimfs;

import java.io.IOException;
import java.nio.file.attribute.FileTime;

/**
 * I3.2 · The deployed stream over a deployed regular file and disk, built in their own package with a fixed clock. The
 * file system in front of them is left out, so this says nothing about Files.newInputStream.
 */
public class MemoryStudy {
    static JimfsInputStream open(RegularFile file, FileTime time) {
        return new JimfsInputStream(file, new FileSystemState(() -> time, () -> {}));
    }

    /** One empty read at any cursor and offset, and then the same positive reads as a twin, over any content. */
    public static boolean empty(byte[] content, int reads, int off) throws IOException {
        FileTime time = FileTime.fromMillis(0);
        RegularFile file = RegularFile.create(0, time, new HeapDisk(8, 4, 0));
        file.write(0, content, 0, content.length);
        JimfsInputStream in = open(file, time), other = open(file, time);
        for (int i = 0; i < reads; i++) {
            int expected = i < content.length ? content[i] & 255 : -1;
            if (in.read() != expected || other.read() != expected) return false;
        }
        byte[] to = {77, 77, 77, 77, 77, 77, 77, 77};
        if (in.read(to, off, 0) != 0) return false;
        for (int i = 0; i < 8; i++) if (to[i] != 77) return false;
        for (int i = 0; i <= content.length; i++) if (in.read() != other.read()) return false;
        return true;
    }
}
