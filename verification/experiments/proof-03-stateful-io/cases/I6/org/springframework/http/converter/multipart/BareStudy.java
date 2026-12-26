package org.springframework.http.converter.multipart;

import java.io.IOException;
import java.io.InputStream;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.http.HttpHeaders;
import org.springframework.util.MultiValueMap;

/**
 * I6.5 · The question of I6.2 with headers that hold nothing. The part keeps its headers and never reads a body through
 * them, so what they are made of (a case-insensitive linked map) is no part of the claim.
 */
public class BareStudy {
    /** A header map with no header. What would change it, or list it, is not expected and says so. */
    static final class None implements MultiValueMap<String, String> {
        public String getFirst(String key) { return null; }
        public List<String> get(Object key) { return null; }
        public boolean containsKey(Object key) { return false; }
        public boolean isEmpty() { return true; }
        public int size() { return 0; }
        public void add(String key, String value) { throw new IllegalStateException(); }
        public void addAll(String key, List<? extends String> values) { throw new IllegalStateException(); }
        public void addAll(MultiValueMap<String, String> values) { throw new IllegalStateException(); }
        public void set(String key, String value) { throw new IllegalStateException(); }
        public void setAll(Map<String, String> values) { throw new IllegalStateException(); }
        public Map<String, String> toSingleValueMap() { throw new IllegalStateException(); }
        public boolean containsValue(Object value) { return false; }
        public List<String> put(String key, List<String> value) { throw new IllegalStateException(); }
        public List<String> remove(Object key) { throw new IllegalStateException(); }
        public void putAll(Map<? extends String, ? extends List<String>> m) { throw new IllegalStateException(); }
        public void clear() { throw new IllegalStateException(); }
        public Set<String> keySet() { throw new IllegalStateException(); }
        public Collection<List<String>> values() { throw new IllegalStateException(); }
        public Set<Map.Entry<String, List<String>>> entrySet() { throw new IllegalStateException(); }
    }

    /** A reads a prefix, B reads everything, and A then finds its own suffix, over any bytes. */
    public static boolean independent(byte[] body, int prefix) throws IOException {
        Part part = Parts.of(new HttpHeaders(new None()), body);
        InputStream a = part.content();
        for (int i = 0; i < prefix; i++) if (a.read() != (body[i] & 255)) return false;
        InputStream b = part.content();
        for (int i = 0; i < body.length; i++) if (b.read() != (body[i] & 255)) return false;
        if (b.read() != -1) return false;
        for (int i = prefix; i < body.length; i++) if (a.read() != (body[i] & 255)) return false;
        return a.read() == -1;
    }
}
