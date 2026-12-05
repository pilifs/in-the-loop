import java.io.File;
import java.io.InputStream;
import java.net.URL;
import java.util.Properties;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import org.apache.commons.imaging.Imaging;
import org.apache.commons.lang3.StringUtils;

public final class P12 {
    private static String loadedLangVersion() throws Exception {
        Package metadata = StringUtils.class.getPackage();
        String version = metadata == null ? null : metadata.getImplementationVersion();
        if (version != null) {
            return version;
        }
        URL location = StringUtils.class.getProtectionDomain().getCodeSource().getLocation();
        if (!"file".equals(location.getProtocol())) {
            return "unknown";
        }
        File source = new File(location.toURI());
        if (!source.isFile()) {
            return "unknown";
        }
        try (JarFile jar = new JarFile(source)) {
            JarEntry entry = jar.getJarEntry("META-INF/maven/org.apache.commons/commons-lang3/pom.properties");
            if (entry == null) {
                return "unknown";
            }
            Properties properties = new Properties();
            try (InputStream data = jar.getInputStream(entry)) {
                properties.load(data);
            }
            return properties.getProperty("version", "unknown");
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("loaded_commons_lang=" + loadedLangVersion());
        System.out.println("recognized_png=" + Imaging.hasImageFileExtension("picture.PNG"));
        System.out.println("unsupported_extension_control=" + Imaging.hasImageFileExtension("picture.zzzz"));
    }
}
