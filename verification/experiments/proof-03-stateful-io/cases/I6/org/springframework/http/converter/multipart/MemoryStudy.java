package org.springframework.http.converter.multipart;

import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.HttpHeaders;

/**
 * I6.3 · The deployed in-memory part, made in its own package the way each side's generator makes it (Parts). No request
 * is parsed and no file is written, so this says nothing about the converter or the disk.
 */
public class MemoryStudy {
    /** A reads a prefix, B reads everything, and A then finds its own suffix, over any bytes. */
    public static boolean independent(byte[] body, int prefix) throws IOException {
        Part part = Parts.of(new HttpHeaders(), body);
        InputStream a = part.content();
        for (int i = 0; i < prefix; i++) if (a.read() != (body[i] & 255)) return false;
        InputStream b = part.content();
        for (int i = 0; i < body.length; i++) if (b.read() != (body[i] & 255)) return false;
        if (b.read() != -1) return false;
        for (int i = prefix; i < body.length; i++) if (a.read() != (body[i] & 255)) return false;
        return a.read() == -1;
    }
}
