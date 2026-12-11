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
        return "normal void return";
    }
}
