package campaign.old;
import org.springframework.boot.buildpack.platform.build.Cache;
public final class OldCache {
    public static String read() { return Cache.volume("work").getVolume().getName(); }
}
