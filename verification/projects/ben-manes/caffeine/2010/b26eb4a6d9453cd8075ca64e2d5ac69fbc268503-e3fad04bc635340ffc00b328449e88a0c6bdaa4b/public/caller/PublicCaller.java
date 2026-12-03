import java.lang.management.ManagementFactory;
import java.lang.reflect.*;
import java.util.*;
import javax.cache.*;
import javax.cache.configuration.MutableConfiguration;
import javax.management.*;

public class PublicCaller {
    public static class Builder extends MBeanServerBuilder {
        static boolean installed;
        static int queries;
        static int removals;
        public MBeanServer newMBeanServer(String domain, MBeanServer outer, MBeanServerDelegate delegate) {
            MBeanServer real = super.newMBeanServer(domain, outer, delegate);
            installed = true;
            return (MBeanServer) Proxy.newProxyInstance(PublicCaller.class.getClassLoader(),
                new Class<?>[]{MBeanServer.class}, (proxy, method, args) -> {
                    if (args != null && args.length > 0 && args[0] instanceof ObjectName name &&
                        name.getDomain().equals("javax.cache") && "proof".equals(name.getKeyProperty("Cache"))) {
                        if (method.getName().equals("queryNames")) queries++;
                        if (method.getName().equals("unregisterMBean")) removals++;
                    }
                    try { return method.invoke(real, args); }
                    catch (InvocationTargetException ex) { throw ex.getCause(); }
                });
        }
    }
    public static String observe(String[] args) throws Exception {
        System.setProperty("javax.management.builder.initial", Builder.class.getName());
        MBeanServer server = ManagementFactory.getPlatformMBeanServer();
        if (!Builder.installed) throw new IllegalStateException("platform MBean probe did not install");
        try (var provider = Caching.getCachingProvider("com.github.benmanes.caffeine.jcache.spi.CaffeineCachingProvider");
             var manager = provider.getCacheManager()) {
            manager.createCache("proof", new MutableConfiguration<>().setManagementEnabled(false).setStatisticsEnabled(false));
            boolean stats = args[0].equals("statistics");
            boolean positive = args[0].equals("positive");
            ObjectName pattern = new ObjectName("javax.cache:type=Cache" +
                (stats ? "Statistics" : "Configuration") + ",Cache=proof,*");
            if (positive) manager.enableManagement("proof", true);
            int before = server.queryNames(pattern,null).size();
            Builder.queries = 0;
            Builder.removals = 0;
            if (stats) manager.enableStatistics("proof", false);
            else manager.enableManagement("proof", false);
            int queries = Builder.queries;
            int removals = Builder.removals;
            int after = server.queryNames(pattern,null).size();
            return "queries=" + queries + "|unregisters=" + removals + "|before=" + before + "|after=" + after;
        }
    }
}
