import java.io.InputStream;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.compress.archivers.zip.ZipFile;
import org.apache.tika.detect.microsoft.ooxml.OPCPackageDetector;
import org.apache.tika.io.TikaInputStream;
import org.apache.tika.mime.MediaType;
import org.apache.tika.mime.MimeTypes;
import org.apache.tika.mime.MimeTypesFactory;

public final class PublicCaller {
    public static String observe(String[] args) throws Exception {
        Path fixture = Path.of("fixtures", "test3mf.3mf");
        // The class origin must be available on all three histories. Only the detector history calls detect.
        Class.forName(OPCPackageDetector.class.getName(), false, PublicCaller.class.getClassLoader());
        byte[] registry;
        try (InputStream stream = MimeTypes.class.getResourceAsStream("tika-mimetypes.xml")) {
            registry = stream.readAllBytes();
        }
        String sha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(registry));
        MimeTypes types = MimeTypesFactory.create(new java.io.ByteArrayInputStream(registry));
        String value;
        switch (args[0]) {
            case "registry":
                MediaType type = types.forName("application/vnd.ms-package.3dmanufacturing-3dmodel+xml").getType();
                value = type + "|" + types.getMediaTypeRegistry().getSupertype(type);
                break;
            case "detector":
                try (ZipFile zip = ZipFile.builder().setPath(fixture).get();
                     TikaInputStream input = TikaInputStream.get(fixture)) {
                    value = new OPCPackageDetector().detect(zip, input).toString();
                }
                break;
            case "control":
                try (java.util.zip.ZipFile independent = new java.util.zip.ZipFile(fixture.toFile())) {
                    boolean model = independent.stream().anyMatch(e -> e.getName().toLowerCase(java.util.Locale.ROOT).endsWith(".model"));
                    value = types.forName("application/zip").getType() + "|" + model;
                }
                break;
            default:
                throw new IllegalArgumentException(args[0]);
        }
        return value + "|" + sha;
    }
}
