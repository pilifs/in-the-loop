package org.springframework.boot.buildpack.platform.build;

import campaign.Evidence;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.boot.buildpack.platform.docker.DockerApi;
import org.springframework.boot.buildpack.platform.docker.TotalProgressPullListener;
import org.springframework.boot.buildpack.platform.docker.type.*;
import org.springframework.boot.buildpack.platform.io.TarArchive;
import org.springframework.boot.buildpack.platform.json.SharedJsonMapper;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;
import static org.mockito.Mockito.*;

public class RecordedBuild {
    public static BuildRequest request() {
        var archive = mock(TarArchive.class);
        return BuildRequest.of(ImageReference.of("my-application"), owner -> archive)
                .withRunImage(ImageReference.of("cloudfoundry/run"));
    }

    static InputStream resource(String name) {
        var input = RecordedBuild.class.getResourceAsStream(name);
        if (input == null) throw new IllegalArgumentException("Missing pinned fixture " + name);
        return input;
    }

    static List<String> strings(JsonNode array) {
        var values = new ArrayList<String>();
        for (var item : array) values.add(item.asString());
        return values;
    }

    static final class AnalyzerReached extends RuntimeException {}

    static class DockerRecording {
        final List<String> phases = new ArrayList<>();
        boolean argsMatch = true, noCacheMount = true, pair, retained;

        void run(BuildRequest request, String name, boolean clean, String label) throws Exception {
            ImageReference cacheRef = ImageReference.of(name);
            var mapper = SharedJsonMapper.get();
            ObjectNode inspection;
            try (var in = resource("image.json"); var metadata = resource("builder-metadata.json")) {
                inspection = (ObjectNode) mapper.readTree(in);
                ((ObjectNode) inspection.at("/Config/Labels")).put("io.buildpacks.builder.metadata",
                        new String(metadata.readAllBytes(), StandardCharsets.UTF_8));
            }
            Image builderImage = Image.of(new ByteArrayInputStream(mapper.writeValueAsBytes(inspection)));
            Image runImage;
            try (var in = resource("run-image.json")) { runImage = Image.of(in); }
            var docker = mock(DockerApi.class);
            var image = mock(DockerApi.ImageApi.class);
            Map<ImageReference, Image> cacheImages = new HashMap<>();
            cacheImages.put(cacheRef, runImage);
            when(docker.image()).thenReturn(image);
            when(docker.volume()).thenReturn(mock(DockerApi.VolumeApi.class));
            when(image.inspect(any())).thenAnswer(call -> cacheImages.get(call.getArgument(0)));
            when(image.inspect(any(), any())).thenAnswer(call -> cacheImages.get(call.getArgument(0)));
            when(image.pull(any(), any(), any(), any())).thenAnswer(call -> {
                TotalProgressPullListener progress = call.getArgument(2);
                progress.onStart(); progress.onFinish();
                ImageReference ref = call.getArgument(0);
                if (ref.inTaggedForm().equals(request.getBuilder().inTaggedForm())) return builderImage;
                if (ref.inTaggedForm().equals(request.getRunImage().inTaggedForm())) return runImage;
                if (cacheImages.containsKey(ref)) return cacheImages.get(ref);
                throw new IllegalArgumentException("Unexpected image reference " + ref);
            });
            doAnswer(call -> { cacheImages.remove(call.getArgument(0)); return null; })
                    .when(image).remove(any(), anyBoolean());
            if (clean) Evidence.field("initialCachePresent", image.inspect(cacheRef) == runImage);
            var containers = mock(DockerApi.ContainerApi.class, call -> {
                if ("wait".equals(call.getMethod().getName())) return ContainerStatus.of(0, null);
                if (!"create".equals(call.getMethod().getName())) return RETURNS_DEFAULTS.answer(call);
                ContainerConfig cfg = call.getArgument(0);
                JsonNode config = mapper.readTree(cfg.toString());
                List<String> args = strings(config.at("/Cmd"));
                String phase = args.get(0).substring(args.get(0).lastIndexOf('/') + 1);
                phases.add(phase);
                Evidence.field(label + "-" + phase + "-args", mapper.writeValueAsString(args));
                var mounts = strings(config.at("/HostConfig/Binds"));
                Evidence.field(label + "-" + phase + "-binds", mapper.writeValueAsString(mounts));
                noCacheMount &= mounts.stream().noneMatch(s -> s.contains(":/cache") || s.contains(":/build-cache") || s.contains(".build:"));
                int flag = args.indexOf("-cache-image");
                pair = flag >= 0 && flag + 1 < args.size() && name.equals(args.get(flag + 1));
                if (clean) {
                    retained = image.inspect(cacheRef) == runImage;
                    throw new AnalyzerReached();
                }
                boolean usesCache = Set.of("analyzer", "restorer", "exporter", "creator").contains(phase);
                String fixture = "lifecycle-" + phase + (usesCache ? "-image-cache" : "") + ".json";
                try (var in = resource(fixture)) {
                    var oracle = strings(mapper.readTree(in).at("/Cmd"));
                    oracle.replaceAll(s -> s.equals("my-cache-image") ? name : s);
                    argsMatch &= args.equals(oracle);
                }
                return ContainerReference.of("recorded-" + phase);
            });
            when(docker.container()).thenReturn(containers);
            var builder = new Builder(BuildLog.to(new PrintStream(new ByteArrayOutputStream())), docker, null);
            try { builder.build(request.withCleanCache(clean)); }
            catch (AnalyzerReached reached) { if (!clean) throw reached; }
        }
    }

    public static void observe(BuildRequest request, String name, boolean clean) throws Exception {
        var untrusted = new DockerRecording();
        untrusted.run(request.withTrustBuilder(false), name, clean, "untrusted");
        if (clean) {
            Evidence.field("firstPhase", String.join(",", untrusted.phases));
            Evidence.field("pair", untrusted.pair);
            Evidence.field("retained", untrusted.retained);
        }
        else {
            var trusted = new DockerRecording();
            trusted.run(request.withTrustBuilder(true), name, false, "trusted");
            Evidence.field("untrusted", String.join(",", untrusted.phases));
            Evidence.field("trusted", String.join(",", trusted.phases));
            Evidence.field("fullArgumentsMatch", untrusted.argsMatch && trusted.argsMatch);
            Evidence.field("noBuildCacheMount", untrusted.noCacheMount && trusted.noCacheMount);
        }
    }
}
