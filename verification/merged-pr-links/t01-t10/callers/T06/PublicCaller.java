package campaign;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.boot.system.ApplicationHome;
import org.springframework.boot.system.ApplicationTemp;

public class PublicCaller {
    static final Path sentinel = Path.of("unused-sentinel").toAbsolutePath();
    static class LegacyTemp extends ApplicationTemp {
        LegacyTemp() { super(PublicCaller.class); }
        public Path getPath() { return sentinel; }
    }
    static class LegacyHome extends ApplicationHome {
        LegacyHome() { super(String.class); }
        @Override public File getSource() { return sentinel.toFile(); }
    }

    static String path(Object target, Class<?> api, String name, Path expected, String label) throws Exception {
        try {
            var result = (Path) api.getMethod(name).invoke(target);
            return result == null ? "null" : result.equals(expected) ? label : result.toString();
        }
        catch (NoSuchMethodException ex) { return "missing"; }
    }

    public static void observe(int id) throws Exception {
        Evidence.bind(ApplicationHome.class);
        var d = Path.of(PublicCaller.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        if (!Files.isDirectory(d)) throw new IllegalStateException("The caller needs a directory code source");
        if (id <= 3) {
            var home = new ApplicationHome(id == 2 ? String.class : PublicCaller.class);
            var file = home.getSource();
            Evidence.field("fileSource", file == null ? null : file.toPath().equals(d) ? "D" : file.toString());
            Evidence.field("fileHome", home.getDir().toPath().equals(d) ? "D" : home.getDir().toString());
            if (id == 2) Evidence.field("fallback", home.getDir().isDirectory());
            if (id != 3) {
                Evidence.field("sourcePath", path(home, ApplicationHome.class, "getSourcePath", d, "D"));
                Evidence.field("homePath", path(home, ApplicationHome.class, "getPath",
                        id == 2 ? home.getDir().toPath() : d, id == 2 ? "fileHome" : "D"));
            }
        }
        else if (id == 4) {
            var temp = new ApplicationTemp(PublicCaller.class);
            var root = temp.getDir().toPath();
            var child = temp.getDir("child").toPath();
            Evidence.field("rootPath", path(temp, ApplicationTemp.class, "getPath", root, "fileHome"));
            Evidence.field("childUnderFile", child.equals(root.resolve("child")));
            Evidence.field("childExists", Files.isDirectory(child));
            try {
                var nio = (Path) ApplicationTemp.class.getMethod("getPath").invoke(temp);
                Evidence.field("childUnderPath", child.equals(nio.resolve("child")));
            }
            catch (NoSuchMethodException ignored) {}
        }
        else if (id == 5) {
            if (!Files.notExists(sentinel)) throw new IllegalStateException("Sentinel must start absent");
            var dir = new LegacyTemp().getDir();
            Evidence.field("atSentinel", dir.toPath().equals(sentinel));
            Evidence.field("exists", Files.exists(dir.toPath()));
            Evidence.field("isDirectory", Files.isDirectory(dir.toPath()));
            Evidence.field("sentinelStillAbsent", Files.notExists(sentinel));
        }
        else {
            var overridden = new LegacyHome();
            Evidence.field("fileOverride", overridden.getSource().toPath().equals(sentinel));
            Evidence.field("sourcePath", path(overridden, ApplicationHome.class, "getSourcePath", sentinel, "overridden"));
        }
    }
}
