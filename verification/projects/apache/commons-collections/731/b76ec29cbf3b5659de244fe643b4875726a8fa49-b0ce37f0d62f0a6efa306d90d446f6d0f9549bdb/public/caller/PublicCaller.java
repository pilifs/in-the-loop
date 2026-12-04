import java.lang.annotation.Annotation;
import java.lang.reflect.Method;
import java.net.URL;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.StringJoiner;
import java.util.jar.JarFile;

import org.apache.commons.collections4.MultiValuedMap;
import org.apache.commons.collections4.Transformer;
import org.apache.commons.collections4.multimap.ArrayListValuedHashMap;
import org.apache.commons.collections4.multimap.TransformedMultiValuedMap;

public final class PublicCaller {
    private enum Wrapper { ORDINARY, NULL_FIELD, CONFIGURED_FIELD, NESTED }

    private static final class Hook extends TransformedMultiValuedMap<String, String> {
        Hook(MultiValuedMap<String, String> base, Transformer<String, String> field) {
            super(base, null, field);
        }

        @Override
        protected String transformValue(String value) {
            return "hook/" + value;
        }
    }

    private static MultiValuedMap<String, String> wrap(MultiValuedMap<String, String> base, Wrapper wrapper) {
        switch (wrapper) {
            case NULL_FIELD:
                return new Hook(base, null);
            case CONFIGURED_FIELD:
                return new Hook(base, value -> "field/" + value);
            case NESTED:
                MultiValuedMap<String, String> inner =
                        TransformedMultiValuedMap.transformingMap(base, null, value -> "inner/" + value);
                return TransformedMultiValuedMap.transformingMap(inner, null, null);
            default:
                return TransformedMultiValuedMap.transformingMap(base, null, null);
        }
    }

    private static String history(Wrapper wrapper, boolean bulk, List<String> values) {
        ArrayListValuedHashMap<String, String> base = new ArrayListValuedHashMap<>();
        base.put("k", "seed");
        List<String> live = base.get("k");
        MultiValuedMap<String, String> map = wrap(base, wrapper);
        String outcome;
        try {
            if (bulk) {
                outcome = Boolean.toString(map.putAll("k", values));
            } else {
                StringJoiner returns = new StringJoiner(",", "[", "]");
                for (String value : values) {
                    returns.add(Boolean.toString(map.put("k", value)));
                }
                outcome = returns.toString();
            }
        } catch (RuntimeException failure) {
            outcome = failure.getClass().getName();
        }
        List<String> retained = new ArrayList<>(live);
        List<String> readback = new ArrayList<>(map.get("k"));
        return outcome + " / [" + String.join(",", retained) + "] / [" + String.join(",", readback)
                + "] / " + base.size();
    }

    private static String tests(List<String> names) throws Exception {
        String binary = "org.apache.commons.collections4.multimap.TransformedMultiValuedMapTest";
        ClassLoader loader = PublicCaller.class.getClassLoader();
        Class<?> type = Class.forName(binary, false, loader);
        URL source = type.getProtectionDomain().getCodeSource().getLocation();
        String entry = binary.replace('.', '/') + ".class";
        try (JarFile jar = new JarFile(Path.of(source.toURI()).toFile())) {
            if (jar.getJarEntry(entry) == null) {
                throw new IllegalStateException("Missing " + entry + " in " + source);
            }
        }
        Class<? extends Annotation> test =
                Class.forName("org.junit.jupiter.api.Test", false, loader).asSubclass(Annotation.class);
        List<String> states = new ArrayList<>();
        for (String name : names) {
            String state;
            try {
                Method method = type.getDeclaredMethod(name);
                state = method.isAnnotationPresent(test) ? "test" : "unannotated";
            } catch (NoSuchMethodException absent) {
                state = "absent";
            }
            System.out.println(String.join("\t", source.toExternalForm(), entry, name, state));
            states.add(state);
        }
        return states.size() == 1 ? states.get(0) : "[" + String.join(",", states) + "]";
    }

    public static String observe(String[] args) throws Exception {
        List<String> values = Arrays.asList(Arrays.copyOfRange(args, 1, args.length));
        switch (args[0]) {
            case "bulk":
                return history(Wrapper.ORDINARY, true, values);
            case "scalar":
                return history(Wrapper.ORDINARY, false, values);
            case "hook":
                return String.join(" || ", history(Wrapper.NULL_FIELD, true, values),
                        history(Wrapper.CONFIGURED_FIELD, true, values), history(Wrapper.NULL_FIELD, false, values),
                        history(Wrapper.CONFIGURED_FIELD, false, values));
            case "nested":
                return history(Wrapper.NESTED, true, values) + " || " + history(Wrapper.NESTED, false, values);
            case "tests":
                return tests(values);
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
