import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.Function;

import org.springframework.boot.autoconfigure.web.WebProperties;
import org.springframework.boot.freemarker.autoconfigure.FreeMarkerProperties;
import org.springframework.boot.graphql.autoconfigure.GraphQlProperties;
import org.springframework.boot.test.mock.web.SpringBootMockServletContext;
import org.springframework.boot.web.server.Compression;
import org.springframework.core.io.DefaultResourceLoader;
import org.springframework.core.io.ResourceLoader;
import org.springframework.mock.web.MockServletContext;

/**
 * Spring Boot #52994: which file a web test sees when several resource locations hold the same name.
 *
 * Four class path roots each hold one of Boot's four locations, so the order of the class loader's URLs and the order
 * of the locations are separate inputs. A file is named by the root the caller wrote it to, never by what it reads.
 * The marker files take up the idea of examples/632-boot-nested-classpath-roots, on ordinary directories.
 */
public class PublicCaller {

    /** Root label and the one location it holds, in the order the Boot documentation gives them. */
    private static final Map<String, String> LOCATION = new LinkedHashMap<>();

    static {
        LOCATION.put("M", "META-INF/resources");
        LOCATION.put("R", "resources");
        LOCATION.put("S", "static");
        LOCATION.put("P", "public");
    }

    private static final String[] ONE = { "/card.txt" };

    private static final String[] FIVE = { "/r.txt", "/s.txt", "/p.txt", "/absent.txt", "/card.txt" };

    /** The files this caller wrote, and a parentless loader over the four roots in a stated order. */
    static final class Fixture implements AutoCloseable {

        private final Path top;

        private final List<String> order;

        private final Map<Path, String> written = new LinkedHashMap<>();

        private final URLClassLoader loader;

        Fixture(String order) throws IOException {
            this.top = Files.createTempDirectory("roots").toRealPath();
            this.order = Arrays.asList(order.split(""));
            for (Map.Entry<String, String> entry : LOCATION.entrySet()) {
                write(entry.getKey(), entry.getValue() + "/card.txt", entry.getKey());
            }
            URL[] urls = new URL[this.order.size()];
            for (int i = 0; i < urls.length; i++) {
                urls[i] = this.top.resolve(this.order.get(i)).toUri().toURL();
            }
            this.loader = new URLClassLoader(urls, null);
        }

        void write(String root, String name, String text) throws IOException {
            Path file = this.top.resolve(root).resolve(name);
            Files.createDirectories(file.getParent());
            Files.writeString(file, text, StandardCharsets.UTF_8);
            this.written.put(file, text);
        }

        /** The names of the challenge: each leaves out one more of the earlier locations. */
        Fixture withFallbacks() throws IOException {
            for (String root : List.of("R", "S", "P")) {
                write(root, LOCATION.get(root) + "/r.txt", root);
            }
            for (String root : List.of("S", "P")) {
                write(root, LOCATION.get(root) + "/s.txt", root);
            }
            write("P", LOCATION.get("P") + "/p.txt", "P");
            return this;
        }

        ResourceLoader resources() {
            return new DefaultResourceLoader(this.loader);
        }

        /** A file by the root and name the caller wrote it under. Anything else is named as foreign. */
        String name(Path file) {
            return this.written.containsKey(file) ? this.top.relativize(file).toString() : "foreign " + file;
        }

        @Override
        public void close() throws IOException {
            this.loader.close();
        }

    }

    /** Both public reads of one path: the selected URL as a written file with its text, and the stream's own text. */
    static String read(Fixture fixture, MockServletContext context, String path) throws Exception {
        URL url = context.getResource(path);
        String byUrl;
        if (url == null) {
            byUrl = "null";
        }
        else {
            try (InputStream in = url.openStream()) {
                byUrl = fixture.name(Path.of(url.toURI())) + " with text " + text(in);
            }
        }
        try (InputStream in = context.getResourceAsStream(path)) {
            return path + ": URL " + byUrl + ", stream " + ((in == null) ? "null" : "text " + text(in));
        }
    }

    private static String text(InputStream in) throws IOException {
        return new String(in.readAllBytes(), StandardCharsets.UTF_8);
    }

    private static String reads(Fixture fixture, MockServletContext context, String[] paths) throws Exception {
        List<String> out = new ArrayList<>();
        for (String path : paths) {
            out.add(read(fixture, context, path));
        }
        return String.join(" | ", out);
    }

    /** The marker each path selects, for one line per lookup. A URL and a stream that differ are both shown. */
    private static List<String> markers(MockServletContext context, String[] paths) throws Exception {
        List<String> out = new ArrayList<>();
        for (String path : paths) {
            URL url = context.getResource(path);
            String byUrl = "null";
            if (url != null) {
                try (InputStream in = url.openStream()) {
                    byUrl = text(in);
                }
            }
            try (InputStream in = context.getResourceAsStream(path)) {
                String byStream = (in == null) ? "null" : text(in);
                out.add(byUrl.equals(byStream) ? byUrl : byUrl + "/" + byStream);
            }
        }
        return out;
    }

    private static SpringBootMockServletContext context(Fixture fixture) {
        return new SpringBootMockServletContext("classpath:site", fixture.resources());
    }

    private static String original() throws Exception {
        try (Fixture fixture = new Fixture("PSRM")) {
            return "loader order " + fixture.order + "; " + reads(fixture, context(fixture), ONE);
        }
    }

    private static String reversed() throws Exception {
        try (Fixture fixture = new Fixture("MRSP")) {
            List<String> holders = new ArrayList<>();
            for (String location : LOCATION.values()) {
                holders.add(String.valueOf(Collections.list(fixture.loader.getResources(location + "/card.txt")).size()));
            }
            return "loader order " + fixture.order + "; roots that hold each full name " + holders + "; " + reads(fixture, context(fixture), ONE);
        }
    }

    private static String base() throws Exception {
        try (Fixture fixture = new Fixture("PSRM")) {
            fixture.write("P", "site/card.txt", "B");
            return "loader order " + fixture.order + "; " + reads(fixture, context(fixture), ONE);
        }
    }

    private static String fallbacks() throws Exception {
        try (Fixture fixture = new Fixture("PSRM").withFallbacks()) {
            return "loader order " + fixture.order + "; one receiver; " + reads(fixture, context(fixture), FIVE);
        }
    }

    private static String otherReads() throws Exception {
        try (Fixture fixture = new Fixture("PSRM").withFallbacks()) {
            SpringBootMockServletContext context = context(fixture);
            List<String> real = new ArrayList<>();
            for (String path : FIVE) {
                String found = context.getRealPath(path);
                real.add((found == null) ? "null" : fixture.name(Path.of(found)));
            }
            return "getRealPath " + real + "; getResourcePaths(/) " + new TreeSet<>(context.getResourcePaths("/"));
        }
    }

    /** Boot's context with its lookup replaced, so that only the choice of location differs. */
    static final class OtherLookup extends SpringBootMockServletContext {

        private final Function<String, String> lookup;

        OtherLookup(Fixture fixture, Function<String, String> lookup) {
            super("classpath:site", fixture.resources());
            this.lookup = lookup;
        }

        @Override
        protected String getResourceLocation(String path) {
            String found = this.lookup.apply(path);
            return (found != null) ? found : getResourceBasePathLocation(path);
        }

    }

    /** The first of the given locations that holds the path. */
    private static Function<String, String> firstOf(Fixture fixture, String roots) {
        return (path) -> {
            for (String root : roots.split("")) {
                String location = LOCATION.get(root);
                if (Files.exists(fixture.top.resolve(root).resolve(location + path))) {
                    return "classpath:" + location + path;
                }
            }
            return null;
        };
    }

    private static String faultyLookups() throws Exception {
        try (Fixture fixture = new Fixture("PSRM").withFallbacks()) {
            Map<String, Function<String, String>> lookups = new LinkedHashMap<>();
            lookups.put("the order of the loader's URLs", firstOf(fixture, String.join("", fixture.order)));
            lookups.put("static before resources", firstOf(fixture, "MSRP"));
            lookups.put("no public", firstOf(fixture, "MRS"));
            Function<String, String> right = firstOf(fixture, "MRSP");
            String[] last = new String[1];
            lookups.put("the last hit after a miss", (path) -> {
                String found = right.apply(path);
                last[0] = (found != null) ? found : last[0];
                return last[0];
            });
            lookups.put("the documented order", right);
            List<String> out = new ArrayList<>();
            for (Map.Entry<String, Function<String, String>> entry : lookups.entrySet()) {
                last[0] = null;
                List<String> one = markers(new OtherLookup(fixture, entry.getValue()), ONE);
                last[0] = null;
                List<String> five = markers(new OtherLookup(fixture, entry.getValue()), FIVE);
                out.add(entry.getKey() + ": one name " + one + ", five names " + five);
            }
            out.add("Boot: one name " + markers(context(fixture), ONE) + ", five names " + markers(context(fixture), FIVE));
            return String.join(" | ", out);
        }
    }

    private static String list(String[] values) {
        return values.length + " " + Arrays.toString(values);
    }

    private static String templates() {
        GraphQlProperties.Schema schema = new GraphQlProperties().getSchema();
        return "GraphQL locations " + list(schema.getLocations()) + "; GraphQL file extensions " + list(schema.getFileExtensions())
                + "; FreeMarker template loader path " + list(new FreeMarkerProperties().getTemplateLoaderPath());
    }

    private static String web() {
        WebProperties.Resources.Chain.Strategy strategy = new WebProperties().getResources().getChain().getStrategy();
        return "compressed MIME types " + list(new Compression().getMimeTypes()) + "; fixed paths " + list(strategy.getFixed().getPaths())
                + "; content paths " + list(strategy.getContent().getPaths());
    }

    private static String altered() {
        GraphQlProperties.Schema schema = new GraphQlProperties().getSchema();
        FreeMarkerProperties freeMarker = new FreeMarkerProperties();
        Compression compression = new Compression();
        WebProperties.Resources.Chain.Strategy strategy = new WebProperties().getResources().getChain().getStrategy();
        for (String[] values : List.of(schema.getLocations(), schema.getFileExtensions(), freeMarker.getTemplateLoaderPath(), compression.getMimeTypes(),
                strategy.getFixed().getPaths())) {
            values[0] = "altered";
        }
        List<String> first = List.of(schema.getLocations()[0], schema.getFileExtensions()[0], freeMarker.getTemplateLoaderPath()[0],
                compression.getMimeTypes()[0], strategy.getFixed().getPaths()[0]);
        return "first instances after the write " + first + "; content paths beside the altered fixed paths " + list(strategy.getContent().getPaths())
                + "; second instances: " + templates() + "; " + web();
    }

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "four locations, loader order P S R M":
                return original();
            case "four locations, loader order M R S P":
                return reversed();
            case "a file under the servlet base":
                return base();
            case "five names on one receiver":
                return fallbacks();
            case "GraphQL and FreeMarker defaults":
                return templates();
            case "compression and resource chain defaults":
                return web();
            case "real paths and a listing":
                return otherReads();
            case "defaults after a write to another instance":
                return altered();
            case "four faulty lookups on the same files":
                return faultyLookups();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
