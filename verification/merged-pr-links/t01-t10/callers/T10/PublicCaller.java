package campaign;

import java.lang.reflect.InvocationTargetException;
import java.util.ArrayList;
import org.gradle.api.Action;
import org.gradle.api.GradleException;
import org.gradle.api.provider.Property;
import org.gradle.testfixtures.ProjectBuilder;
import org.springframework.boot.gradle.tasks.bundling.CacheSpec;
import org.springframework.boot.buildpack.platform.build.Cache;
import org.springframework.boot.buildpack.platform.build.RecordedBuild;

public class PublicCaller {
    static final String NAME = "example/cache:v1";

    @SuppressWarnings("unchecked")
    static String select(CacheSpec spec, String kind) throws Exception {
        try {
            if ("volume".equals(kind)) spec.volume(v -> v.getName().set("work"));
            else {
                var method = CacheSpec.class.getMethod("image", Action.class);
                Action<Object> set = obj -> {
                    try {
                        var name = (Property<String>) obj.getClass().getMethod("getName").invoke(obj);
                        name.set(NAME);
                    }
                    catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
                };
                method.invoke(spec, set);
            }
            return "accepted";
        }
        catch (NoSuchMethodException e) { return "missing"; }
        catch (GradleException e) { return "GradleException"; }
        catch (InvocationTargetException e) {
            if (e.getCause() instanceof GradleException) return "GradleException";
            throw e;
        }
    }

    static String image(Cache cache) throws Exception {
        try {
            var getter = Cache.class.getMethod("getImage");
            var value = getter.invoke(cache);
            return value == null ? "null" : String.valueOf(getter.getReturnType().getMethod("getName").invoke(value));
        }
        catch (NoSuchMethodException e) { return "absent"; }
    }

    public static void observe(int id) throws Exception {
        Evidence.bind(Cache.class);
        if (id == 5) {
            try { Evidence.field("oldClient", Class.forName("campaign.old.OldCache").getMethod("read").invoke(null)); }
            catch (InvocationTargetException ex) {
                if (!(ex.getCause() instanceof LinkageError linkage)) throw ex;
                Evidence.field("oldClient", "LinkageError");
                Evidence.field("exception", linkage.getClass().getName());
            }
            return;
        }
        var objects = ProjectBuilder.builder().build().getObjects();
        var spec = new CacheSpec(objects);
        if (id == 1 || id == 2) {
            var actions = new ArrayList<String>();
            for (String kind : id == 1 ? new String[]{"image","volume"} : new String[]{"volume","image"})
                actions.add(select(spec, kind));
            var cache = spec.asCache();
            Evidence.field("actions", String.join(",", actions));
            Evidence.field("image", image(cache));
            Evidence.field("volume", cache.getVolume() == null ? null : cache.getVolume().getName());
            Evidence.field("bind", cache.getBind());
        }
        else if (id == 3) {
            select(spec, "volume");
            var original = RecordedBuild.request();
            var previous = original.getBuildCache();
            var updated = original.withBuildCache(spec.asCache());
            Evidence.field("differentRequest", updated != original);
            Evidence.field("originalUnchanged", previous == original.getBuildCache());
            Evidence.field("volume", updated.getBuildCache().getVolume().getName());
        }
        else if ("missing".equals(select(spec, "image"))) Evidence.field("image", "absent");
        else {
            var request = RecordedBuild.request().withBuildCache(spec.asCache());
            Evidence.field("image", image(request.getBuildCache()));
            RecordedBuild.observe(request, NAME, id == 6);
        }
    }
}
