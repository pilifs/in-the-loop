import java.util.ArrayList;
import java.util.List;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.ObjectName;
import org.springframework.jmx.export.MBeanExporter;
import org.springframework.jmx.export.MBeanExporterListener;
import org.springframework.jmx.support.RegistrationPolicy;

public class PublicCaller {
    public interface ProbeMBean {
        String getName();
    }

    public static final class Probe implements ProbeMBean {
        private final String name;

        public Probe(String name) {
            this.name = name;
        }

        @Override
        public String getName() {
            return name;
        }
    }

    private static class Events implements MBeanExporterListener {
        final List<String> log = new ArrayList<>();

        @Override
        public void mbeanRegistered(ObjectName name) {
            log.add("+" + name.getKeyProperty("type"));
        }

        @Override
        public void mbeanUnregistered(ObjectName name) {
            log.add("-" + name.getKeyProperty("type"));
        }
    }

    private static String read(MBeanServer server, ObjectName name) throws Exception {
        return server.isRegistered(name) ? (String) server.getAttribute(name, "Name") : "absent";
    }

    public static String observe(String[] args) throws Exception {
        var server = MBeanServerFactory.newMBeanServer();
        var a = new ObjectName("test:type=A");
        var b = new ObjectName("test:type=B");
        server.registerMBean(new Probe("foreign"), a);
        try {
            var exporter = new MBeanExporter();
            exporter.setServer(server);
            exporter.setRegistrationPolicy(args[0].equals("3")
                    ? RegistrationPolicy.REPLACE_EXISTING : RegistrationPolicy.IGNORE_EXISTING);
            var events = new Events();
            if (args[0].equals("4")) {
                exporter.setListeners(events);
            }
            exporter.afterPropertiesSet();
            if (args[0].equals("2")) {
                exporter.registerManagedResource(new Probe("owned"), b);
                exporter.registerManagedResource(new Probe("candidate"), a);
            } else {
                exporter.registerManagedResource(new Probe("candidate"), a);
                exporter.registerManagedResource(new Probe("owned"), b);
            }
            String before = "A=" + read(server, a) + " B=" + read(server, b);
            String registrations = events.log.toString();
            exporter.destroy();
            return before + " / A=" + read(server, a) + " B=" + read(server, b)
                    + " registered=" + registrations + " events=" + events.log;
        } finally {
            for (ObjectName name : List.of(a, b)) {
                if (server.isRegistered(name)) {
                    server.unregisterMBean(name);
                }
            }
        }
    }
}
