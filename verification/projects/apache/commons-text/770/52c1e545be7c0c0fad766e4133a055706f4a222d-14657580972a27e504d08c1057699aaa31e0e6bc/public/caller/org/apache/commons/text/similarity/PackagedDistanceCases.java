package org.apache.commons.text.similarity;

import java.lang.reflect.Method;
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
        return Class.forName("org.junit.jupiter.params.provider.Arguments").getMethod("get");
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
