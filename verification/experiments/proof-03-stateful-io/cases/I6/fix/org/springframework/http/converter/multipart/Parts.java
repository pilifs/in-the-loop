package org.springframework.http.converter.multipart;

import org.springframework.http.HttpHeaders;

/** Makes a part of bytes in memory as the landed PartGenerator.InMemoryState does. */
final class Parts {
    static Part of(HttpHeaders headers, byte[] bytes) {
        return DefaultParts.part(headers, bytes);
    }
}
