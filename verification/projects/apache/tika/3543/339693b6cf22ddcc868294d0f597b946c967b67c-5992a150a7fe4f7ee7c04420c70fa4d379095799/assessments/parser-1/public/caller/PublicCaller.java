import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.apache.commons.compress.archivers.zip.ZipFile;
import org.apache.tika.detect.microsoft.ooxml.OPCPackageDetector;
import org.apache.tika.extractor.EmbeddedDocumentExtractor;
import org.apache.tika.io.TikaInputStream;
import org.apache.tika.metadata.HttpHeaders;
import org.apache.tika.metadata.Metadata;
import org.apache.tika.metadata.TikaCoreProperties;
import org.apache.tika.mime.MediaType;
import org.apache.tika.parser.ParseContext;
import org.apache.tika.parser.pkg.ZipParser;
import org.xml.sax.ContentHandler;
import org.xml.sax.helpers.DefaultHandler;

public final class PublicCaller {
    private static final String LEGACY = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml";

    public static String observe(String[] args) throws Exception {
        Path fixture = Path.of("fixtures", "test3mf.3mf");
        Metadata metadata = new Metadata();
        // Each history binds the same providers. Only the detected history calls the detector.
        Class.forName(OPCPackageDetector.class.getName(), false, PublicCaller.class.getClassLoader());
        switch (args[0]) {
            case "detected":
                try (ZipFile zip = ZipFile.builder().setPath(fixture).get();
                     TikaInputStream input = TikaInputStream.get(fixture)) {
                    metadata.set(HttpHeaders.CONTENT_TYPE, new OPCPackageDetector().detect(zip, input).toString());
                }
                break;
            case "legacy":
                metadata.set(HttpHeaders.CONTENT_TYPE, LEGACY);
                break;
            case "canonical":
                metadata.set(HttpHeaders.CONTENT_TYPE, "model/3mf");
                break;
            case "untyped":
                break;
            default:
                throw new IllegalArgumentException(args[0]);
        }
        List<String> embedded = new ArrayList<>();
        ParseContext context = new ParseContext();
        context.set(EmbeddedDocumentExtractor.class, new EmbeddedDocumentExtractor() {
            @Override
            public boolean shouldParseEmbedded(Metadata child, ParseContext ctx) {
                return true;
            }

            @Override
            public void parseEmbedded(TikaInputStream stream, ContentHandler handler, Metadata child,
                                      ParseContext ctx, boolean outputHtml) {
                embedded.add(child.get(TikaCoreProperties.RESOURCE_NAME_KEY));
            }
        });
        try (TikaInputStream input = TikaInputStream.get(fixture)) {
            new ZipParser().parse(input, new DefaultHandler(), metadata, context);
        }
        Collections.sort(embedded);
        try (java.util.zip.ZipFile independent = new java.util.zip.ZipFile(fixture.toFile())) {
            List<String> members = independent.stream().filter(entry -> !entry.isDirectory())
                    .map(java.util.zip.ZipEntry::getName).sorted().toList();
            return metadata.get(HttpHeaders.CONTENT_TYPE) + "|" + String.join(",", embedded)
                    + "|archiveMatches=" + embedded.equals(members)
                    + "|clean=" + (metadata.get(TikaCoreProperties.CONTAINER_EXCEPTION) == null);
        }
    }

    public static boolean advertisesBaseType(int selector) {
        MediaType type = MediaType.application(selector == 0 ? "zip" : "java-archive");
        return new ZipParser().getSupportedTypes(new ParseContext()).contains(type);
    }

    public static void main(String[] args) {
        System.out.println(advertisesBaseType(Integer.parseInt(args[0])));
    }
}
