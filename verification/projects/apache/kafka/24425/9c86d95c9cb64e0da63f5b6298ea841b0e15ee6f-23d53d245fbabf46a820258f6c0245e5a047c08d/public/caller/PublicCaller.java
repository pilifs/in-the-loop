import java.lang.reflect.Proxy;
import java.util.*;
import org.apache.kafka.common.Uuid;
import org.apache.kafka.common.utils.internals.ImplicitLinkedHashCollection;
import org.apache.kafka.server.share.CachedSharePartition;
import org.apache.kafka.server.share.ShareGroupListener;
import org.apache.kafka.server.share.session.*;

public class PublicCaller {
    private static final String GROUP = "G";
    private static final String MEMBER = new Uuid(1,2).toString();
    private static ImplicitLinkedHashCollection<CachedSharePartition> partitions(int count) {
        ImplicitLinkedHashCollection<CachedSharePartition> entries = new ImplicitLinkedHashCollection<>(count);
        for (int i = 0; i < count; ++i) entries.add(new CachedSharePartition("T", new Uuid(3,4), i, false));
        return entries;
    }

    public static String observe(String[] args) {
        ShareSessionCache cache = new ShareSessionCache(3);
        ShareSessionKey key = cache.maybeCreateSession(GROUP, MEMBER, partitions(1), "old");
        ShareSession first = cache.get(key);
        List<String> events = new ArrayList<>();
        // The two published interfaces differ in the leave method's arity.
        ShareGroupListener listener = (ShareGroupListener) Proxy.newProxyInstance(
            ShareGroupListener.class.getClassLoader(), new Class<?>[]{ShareGroupListener.class}, (self, method, values) -> {
                if (method.getName().equals("onMemberLeave") && GROUP.equals(values[0]) && MEMBER.equals(values[1]))
                    events.add("leave");
                else if (method.getName().equals("onGroupEmpty") && GROUP.equals(values[0])) events.add("empty");
                else throw new AssertionError(method.getName());
                return null;
            });
        cache.registerShareGroupListener(listener);
        if (args[0].equals("8")) {
            cache.connectionDisconnectListener().onDisconnect("old");
            var method = Arrays.stream(ShareGroupListener.class.getDeclaredMethods())
                .filter(m -> m.getName().equals("onMemberLeave")).findFirst().orElseThrow();
            return method.getName() + Arrays.toString(method.getParameterTypes()) + "|" + events + "|" + cache.size() + "|" + cache.totalPartitions();
        }
        if (args[0].equals("3")) cache.connectionDisconnectListener().onDisconnect("unknown");
        else {
            cache.connectionDisconnectListener().onDisconnect("old");
            cache.remove(key);
            if (!key.equals(cache.maybeCreateSession(GROUP, MEMBER, partitions(5), "new")))
                throw new AssertionError("replacement key");
            if (args[0].equals("7")) cache.connectionDisconnectListener().onDisconnect("new");
        }
        ShareSession session = cache.get(key);
        return events + "|" + (session == null ? "absent" : session.connectionId()) + "|" + cache.size()
            + "|" + cache.numMembers(GROUP) + "|" + cache.totalPartitions()
            + (args[0].equals("3") ? "|same=" + (session == first) : "");
    }
}
