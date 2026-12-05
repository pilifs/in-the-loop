import java.io.File;
import java.io.InputStream;
import java.util.Properties;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import org.apache.commons.imaging.formats.png.PngImageParser;
import org.apache.commons.lang3.StringUtils;

public final class P12 {
    private static String loadedVersion() throws Exception {
        String manifestVersion = StringUtils.class.getPackage().getImplementationVersion();
        if (manifestVersion != null) {
            return manifestVersion;
        }
        File container = new File(StringUtils.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        if (container.isFile()) {
            try (JarFile jar = new JarFile(container)) {
                JarEntry entry = jar.getJarEntry("META-INF/maven/org.apache.commons/commons-lang3/pom.properties");
                if (entry != null) {
                    try (InputStream in = jar.getInputStream(entry)) {
                        Properties properties = new Properties();
                        properties.load(in);
                        return properties.getProperty("version", "unreported");
                    }
                }
            }
        }
        return "unreported";
    }

    public static void main(String[] args) throws Exception {
        PngImageParser parser = new PngImageParser();
        System.out.println("control_png=" + parser.canAcceptExtension("sample.PnG"));
        System.out.println("control_text=" + parser.canAcceptExtension("sample.txt"));
        System.out.println("loaded_commons_lang3=" + loadedVersion());
    }
}
