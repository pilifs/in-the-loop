package org.apache.commons.text.similarity;

import java.io.IOException;
import java.lang.reflect.Method;
import java.net.URISyntaxException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Iterator;
import java.util.StringJoiner;
import java.util.stream.Stream;

/** Package access to the shipped providers. Late binding keeps JUnit off the distance caller's class path. */
public final class PackagedDistanceCases {
    private static Stream<?> provider(String name) throws ReflectiveOperationException {
        Class<?> fixture = Class.forName("org.apache.commons.text.similarity.DamerauLevenshteinDistanceTest");
        return (Stream<?>) fixture.getDeclaredMethod(name).invoke(null);
    }

    private static Method argumentValues() throws ReflectiveOperationException {
        Class<?> arguments = Class.forName("org.junit.jupiter.params.provider.Arguments");
        // The classifier uses the JUnit dependency retained in the attached-test-jar receipt.
        try {
            Path jar = Path.of(arguments.getProtectionDomain().getCodeSource().getLocation().toURI());
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(jar));
            if (!jar.getFileName().toString().equals("junit-jupiter-params-5.14.4.jar")
                    || !HexFormat.of().formatHex(digest).equals(
                            "28f2a8dab5b9d259b18fa6b0ba5a6f302cbc70dd875f42032ea9e3afea09a870")) {
                throw new IllegalStateException("Arguments must load from the pinned JUnit parameters archive");
            }
        } catch (IOException | URISyntaxException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("Could not verify the defining archive of Arguments", e);
        }
        return arguments.getMethod("get");
    }

    private static String tuple(Object[] values, int arity) {
        if (values.length != arity) {
            throw new IllegalArgumentException("Unexpected fixture arity");
        }
        StringJoiner row = new StringJoiner(",", "(", ")");
        for (int i = 0; i < arity; i++) {
            if (i < 2) {
                String text = (String) values[i];
                if (text.matches(".*[(),\\\"\\[\\]].*")) {
                    throw new IllegalArgumentException("Unexpected delimiter in fixture");
                }
                row.add(text.isEmpty() ? "\"\"" : text);
            } else {
                row.add(((Integer) values[i]).toString());
            }
        }
        return row.toString();
    }

    public static String nonAsciiLimitedRows() throws ReflectiveOperationException {
        Method get = argumentValues();
        StringJoiner selected = new StringJoiner(",", "[", "]");
        try (Stream<?> stream = provider("limitedDamerauLevenshteinDistanceTestCases")) {
            Iterator<?> rows = stream.iterator();
            while (rows.hasNext()) {
                Object[] values = (Object[]) get.invoke(rows.next());
                if (((String) values[0]).chars().anyMatch(c -> c > 127)) {
                    selected.add(tuple(values, 4));
                }
            }
        }
        return selected.toString();
    }

    private static String first(String name, int arity) throws ReflectiveOperationException {
        try (Stream<?> stream = provider(name)) {
            Object[] values = (Object[]) argumentValues().invoke(stream.findFirst().orElseThrow());
            return tuple(values, arity);
        }
    }

    public static String originalFirstRows() throws ReflectiveOperationException {
        return first("limitedDamerauLevenshteinDistanceTestCases", 4)
                + " / " + first("unlimitedDamerauLevenshteinDistanceTestCases", 3);
    }
}
