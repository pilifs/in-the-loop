package com.google.common.jimfs;

import java.io.IOException;
import java.nio.file.attribute.FileTime;

/** I3, any number of operations, on the deployed stream, file, disk and lock that MemoryStudy sets up. */
public class HistoryStudy {
    /**
     * I3.6: any number of reads over any content, each of one byte or of none to three into an array, as the script says.
     * An empty read gives zero wherever the stream is and moves nothing. The account is a position and never asks the stream.
     */
    public static boolean reads(byte[] content, int steps, int script) throws IOException {
        FileTime time = FileTime.fromMillis(0);
        RegularFile file = RegularFile.create(0, time, new HeapDisk(8, 4, 0));
        file.write(0, content, 0, content.length);
        JimfsInputStream in = MemoryStudy.open(file, time);
        byte[] to = new byte[3];
        int at = 0;
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            int left = content.length - at;
            if ((script & 1) == 0) {
                if (in.read() != (left > 0 ? content[at] & 255 : -1)) return false;
                if (left > 0) at++;
            } else {
                int asked = script >>> 1 & 3, moved = Math.min(asked, left);
                if (in.read(to, 0, asked) != (asked > 0 && left == 0 ? -1 : moved)) return false;
                if (moved > 0 && to[0] != content[at] || moved > 1 && to[1] != content[at + 1] || moved > 2 && to[2] != content[at + 2]) return false;
                at += moved;
            }
        }
        return true;
    }

    /** Positive control: one empty read away from the end. */
    public static boolean control(int off) throws IOException {
        return MemoryStudy.empty(new byte[] {1, 2, 3}, 1, off);
    }

    /** False control: a rule that reports the end before it looks at the request. */
    public static boolean endFirst(int off) throws IOException {
        FileTime time = FileTime.fromMillis(0);
        JimfsInputStream in = MemoryStudy.open(RegularFile.create(0, time, new HeapDisk(8, 4, 0)), time);
        return in.read() == -1 && in.read(new byte[8], off, 0) == -1;
    }
}
