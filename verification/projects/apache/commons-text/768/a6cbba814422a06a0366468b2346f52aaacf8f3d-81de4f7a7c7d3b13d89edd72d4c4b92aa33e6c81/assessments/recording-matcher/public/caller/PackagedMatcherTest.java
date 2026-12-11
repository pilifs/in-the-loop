import java.io.File;
import java.net.URL;
import java.util.jar.JarFile;

final class PackagedMatcherTest {
    private static final String PACKAGE = "org.apache.commons.text.matcher.";

    private static URL archive(Class<?> type) {
        return type.getProtectionDomain().getCodeSource().getLocation();
    }

    private static URL testsJar() throws ClassNotFoundException {
        return archive(Class.forName(PACKAGE + "StringMatcherFactoryTest", false,
                PackagedMatcherTest.class.getClassLoader()));
    }

    static String member(String name) throws Exception {
        try (JarFile jar = new JarFile(new File(testsJar().toURI()))) {
            return jar.getJarEntry(PACKAGE.replace('.', '/') + name).getName();
        }
    }

    private static void checkLoadedMember(Class<?> type, String expected) throws Exception {
        String member = "/" + type.getName().replace('.', '/') + ".class";
        try (java.io.InputStream stream = type.getResourceAsStream(member)) {
            java.security.MessageDigest hash = java.security.MessageDigest.getInstance("SHA-256");
            byte[] buffer = new byte[4096];
            int count;
            while ((count = stream.read(buffer)) != -1) {
                hash.update(buffer, 0, count);
            }
            String actual = String.format("%064x", new java.math.BigInteger(1, hash.digest()));
            if (!actual.equals(expected)) {
                throw new IllegalStateException("Class digest differs for " + member);
            }
        }
    }

    static String invokeRegression() throws Exception {
        URL jar = testsJar();
        Class<?> test = Class.forName(PACKAGE + "StringMatcherTest");
        if (!jar.equals(archive(test))) {
            throw new IllegalStateException("Regression loaded from a different archive");
        }
        Object instance = test.getConstructor().newInstance();
        java.lang.reflect.Method regression = test.getMethod("testIsMatchCharSequencePassesBufferStartThrough");
        regression.invoke(instance);
        Class<?> matcher = Class.forName(test.getName() + "$RecordingMatcher", false, test.getClassLoader());
        if (regression.getReturnType() != Void.TYPE || !jar.equals(archive(matcher))) {
            throw new IllegalStateException("Unexpected signature or nested matcher archive");
        }
        checkLoadedMember(test, "0eae418b826364d7c54c95c1813f7453e945e311e24b5af672ab1249b7569a9c");
        checkLoadedMember(matcher, "256cf2750c9fed60579a9d51580902e91dd16bbfabfd80ebc2ab5313ed87716a");
        return "normal void return";
    }
}
