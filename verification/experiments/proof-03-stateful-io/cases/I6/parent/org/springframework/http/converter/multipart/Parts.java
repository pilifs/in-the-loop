package org.springframework.http.converter.multipart;

import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.HttpHeaders;

/** Makes a part of bytes in memory as the parent's PartGenerator.InMemoryState does. */
final class Parts {
    static Part of(HttpHeaders headers, byte[] bytes) {
        return DefaultParts.part(headers, DefaultDataBufferFactory.sharedInstance.wrap(bytes));
    }
}
