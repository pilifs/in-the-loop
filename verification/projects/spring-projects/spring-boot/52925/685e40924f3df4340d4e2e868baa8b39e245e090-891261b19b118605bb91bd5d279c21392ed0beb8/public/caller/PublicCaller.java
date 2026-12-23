import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.ToIntFunction;

import org.apache.catalina.connector.Connector;
import org.apache.catalina.connector.CoyoteAdapter;
import org.apache.coyote.AbstractProtocol;
import org.apache.coyote.ajp.AjpNioProtocol;
import org.apache.coyote.http11.AbstractHttp11Protocol;
import org.apache.coyote.http11.Http11NioProtocol;
import org.apache.tomcat.util.net.AbstractEndpoint;

import org.springframework.boot.autoconfigure.web.WebProperties;
import org.springframework.boot.tomcat.TomcatConnectorCustomizer;
import org.springframework.boot.tomcat.autoconfigure.TomcatServerProperties;
import org.springframework.boot.tomcat.autoconfigure.TomcatWebServerFactoryCustomizer;
import org.springframework.boot.tomcat.servlet.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.autoconfigure.ServerProperties;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.util.unit.DataSize;

/**
 * Spring Boot #52925: whether each configured Tomcat value reaches its own handler property.
 *
 * The factory's callbacks are applied to a connector of the caller's, in the factory's order, and the handler is read
 * through its public getters. No connector is started. Tomcat answers getMaxKeepAliveRequests() with 1 until the
 * endpoint's socket is bound, so the stored number is read from the endpoint's field beside the getters.
 */
public class PublicCaller {

    /** The eleven readings in the brief's order. */
    private static final Map<String, ToIntFunction<AbstractHttp11Protocol<?>>> READINGS = new LinkedHashMap<>();

    static {
        READINGS.put("maxHttpRequestHeaderSize", AbstractHttp11Protocol::getMaxHttpRequestHeaderSize);
        READINGS.put("maxHttpResponseHeaderSize", AbstractHttp11Protocol::getMaxHttpResponseHeaderSize);
        READINGS.put("maxThreads", AbstractHttp11Protocol::getMaxThreads);
        READINGS.put("minSpareThreads", AbstractHttp11Protocol::getMinSpareThreads);
        READINGS.put("maxQueueSize", AbstractHttp11Protocol::getMaxQueueSize);
        READINGS.put("acceptCount", AbstractHttp11Protocol::getAcceptCount);
        READINGS.put("processorCache", AbstractHttp11Protocol::getProcessorCache);
        READINGS.put("maxConnections", AbstractHttp11Protocol::getMaxConnections);
        READINGS.put("connectionTimeout", AbstractHttp11Protocol::getConnectionTimeout);
        READINGS.put("maxKeepAliveRequests", AbstractHttp11Protocol::getMaxKeepAliveRequests);
        READINGS.put("maxSwallowSize", AbstractHttp11Protocol::getMaxSwallowSize);
    }

    /** The settings of the public scenario. A row changes the ones it names. */
    static final class Settings {

        private final ServerProperties server = new ServerProperties();

        private final TomcatServerProperties tomcat = new TomcatServerProperties();

        Settings() {
            this.server.setMaxHttpRequestHeaderSize(DataSize.ofBytes(4097));
            this.tomcat.setMaxHttpResponseHeaderSize(DataSize.ofBytes(6145));
            this.tomcat.getThreads().setMax(41);
            this.tomcat.getThreads().setMinSpare(5);
            this.tomcat.getThreads().setMaxQueueCapacity(73);
            this.tomcat.setAcceptCount(17);
            this.tomcat.setProcessorCache(29);
            this.tomcat.setMaxConnections(127);
            this.tomcat.setConnectionTimeout(Duration.ofMillis(1501));
            this.tomcat.setMaxKeepAliveRequests(31);
            this.tomcat.setMaxSwallowSize(DataSize.ofBytes(8193));
        }

        /** The callbacks Boot registers for these settings, in the factory's iteration order. */
        List<TomcatConnectorCustomizer> callbacks() {
            TomcatServletWebServerFactory factory = new TomcatServletWebServerFactory(0);
            new TomcatWebServerFactoryCustomizer(new MockEnvironment(), this.server, this.tomcat, new WebProperties()).customize(factory);
            return new ArrayList<>(factory.getConnectorCustomizers());
        }

    }

    private static List<Integer> tuple(AbstractHttp11Protocol<?> handler) {
        return READINGS.values().stream().map((reading) -> reading.applyAsInt(handler)).toList();
    }

    /** The keep-alive limit the endpoint stores, which its getter hides while the endpoint is not bound. */
    private static int storedKeepAlive(AbstractProtocol<?> handler) throws Exception {
        Method endpoint = AbstractProtocol.class.getDeclaredMethod("getEndpoint");
        endpoint.setAccessible(true);
        Field stored = AbstractEndpoint.class.getDeclaredField("maxKeepAliveRequests");
        stored.setAccessible(true);
        return stored.getInt(endpoint.invoke(handler));
    }

    private static String state(AbstractHttp11Protocol<?> handler) throws Exception {
        return "getters " + tuple(handler) + ", stored maxKeepAliveRequests " + storedKeepAlive(handler);
    }

    private static Connector apply(AbstractProtocol<?> handler, List<TomcatConnectorCustomizer> callbacks) {
        Connector connector = new Connector(handler);
        callbacks.forEach((callback) -> callback.customize(connector));
        return connector;
    }

    private static String once(Settings settings, Consumer<Http11NioProtocol> before) throws Exception {
        Http11NioProtocol handler = new Http11NioProtocol();
        before.accept(handler);
        List<TomcatConnectorCustomizer> callbacks = settings.callbacks();
        Connector connector = apply(handler, callbacks);
        return callbacks.size() + " callbacks; " + state(handler) + "; connector " + connector.getStateName();
    }

    private static String complete() throws Exception {
        return once(new Settings(), (handler) -> {
        });
    }

    private static Settings capped() {
        Settings settings = new Settings();
        settings.tomcat.getThreads().setMax(3);
        return settings;
    }

    private static String cappedThreads() throws Exception {
        return once(capped(), (handler) -> {
        });
    }

    private static String zeroResponseLimit() throws Exception {
        Settings settings = new Settings();
        settings.tomcat.setMaxHttpResponseHeaderSize(DataSize.ofBytes(0));
        return once(settings, (handler) -> handler.setMaxHttpResponseHeaderSize(3333));
    }

    private static String recovery() throws Exception {
        Http11NioProtocol handler = new Http11NioProtocol();
        apply(handler, capped().callbacks());
        String before = state(handler);
        handler.setMaxThreads(41);
        return "capped: " + before + "; after setMaxThreads(41) alone: " + state(handler);
    }

    /** Which readings each callback changes, one callback at a time on one handler. */
    private static String oneAtATime() throws Exception {
        Http11NioProtocol handler = new Http11NioProtocol();
        Connector connector = new Connector(handler);
        List<String> names = new ArrayList<>(READINGS.keySet());
        List<String> out = new ArrayList<>();
        out.add("fresh handler: " + state(handler));
        int turn = 0;
        for (TomcatConnectorCustomizer callback : new Settings().callbacks()) {
            List<Integer> earlier = tuple(handler);
            int earlierStored = storedKeepAlive(handler);
            callback.customize(connector);
            List<Integer> later = tuple(handler);
            int laterStored = storedKeepAlive(handler);
            List<String> changes = new ArrayList<>();
            for (int i = 0; i < names.size(); i++) {
                if (!earlier.get(i).equals(later.get(i))) {
                    changes.add(names.get(i) + " " + earlier.get(i) + " to " + later.get(i));
                }
            }
            if (earlierStored != laterStored) {
                changes.add("stored maxKeepAliveRequests " + earlierStored + " to " + laterStored);
            }
            out.add(++turn + " " + (changes.isEmpty() ? "none of them" : String.join(" and ", changes)));
        }
        return String.join(" | ", out);
    }

    /** The same handler with its socket bound to a free loopback port, and unbound again. Nothing accepts on it. */
    private static String bound() throws Exception {
        Http11NioProtocol handler = new Http11NioProtocol();
        Connector connector = apply(handler, new Settings().callbacks());
        List<Integer> before = tuple(handler);
        handler.setAdapter(new CoyoteAdapter(connector));
        handler.setAddress(InetAddress.getLoopbackAddress());
        handler.setPort(0);
        handler.init();
        List<Integer> during;
        boolean listening;
        try {
            during = tuple(handler);
            listening = handler.getLocalPort() > 0;
        }
        finally {
            handler.destroy();
        }
        return "getters before " + before + "; bound to a local port " + listening + ", getters " + during + "; after destroy " + tuple(handler)
                + "; connector " + connector.getStateName();
    }

    private static List<Integer> shared(AbstractProtocol<?> handler) {
        return List.of(handler.getMaxThreads(), handler.getMinSpareThreads(), handler.getMaxQueueSize(), handler.getAcceptCount(),
                handler.getProcessorCache(), handler.getMaxConnections(), handler.getConnectionTimeout());
    }

    private static String ajp() throws Exception {
        AjpNioProtocol handler = new AjpNioProtocol();
        String fresh = shared(handler) + ", stored maxKeepAliveRequests " + storedKeepAlive(handler);
        List<TomcatConnectorCustomizer> callbacks = new Settings().callbacks();
        Connector connector = apply(handler, callbacks);
        return "AjpNioProtocol fresh " + fresh + "; after " + callbacks.size() + " callbacks " + shared(handler) + ", stored maxKeepAliveRequests "
                + storedKeepAlive(handler) + "; connector " + connector.getStateName();
    }

    private static String nonPositive() throws Exception {
        Settings settings = new Settings();
        settings.server.setMaxHttpRequestHeaderSize(DataSize.ofBytes(0));
        settings.tomcat.setMaxHttpResponseHeaderSize(DataSize.ofBytes(0));
        settings.tomcat.getThreads().setMax(0);
        settings.tomcat.getThreads().setMinSpare(0);
        settings.tomcat.getThreads().setMaxQueueCapacity(0);
        settings.tomcat.setAcceptCount(0);
        settings.tomcat.setMaxConnections(0);
        settings.tomcat.setProcessorCache(-1);
        settings.tomcat.setConnectionTimeout(Duration.ofMillis(-1));
        settings.tomcat.setMaxKeepAliveRequests(-1);
        settings.tomcat.setMaxSwallowSize(DataSize.ofBytes(-1));
        return once(settings, (handler) -> {
            handler.setMaxHttpRequestHeaderSize(3331);
            handler.setMaxHttpResponseHeaderSize(3333);
            handler.setMaxThreads(47);
            handler.setMinSpareThreads(7);
            handler.setMaxQueueSize(79);
            handler.setAcceptCount(19);
            handler.setProcessorCache(37);
            handler.setMaxConnections(131);
            handler.setConnectionTimeout(1607);
            handler.setMaxKeepAliveRequests(43);
            handler.setMaxSwallowSize(9001);
        });
    }

    /** Eleven direct writes of the caller's own, right except where a fault says otherwise. No callback of Boot runs. */
    private static Http11NioProtocol written(int maxThreads, int responseLimit, String fault) {
        Http11NioProtocol handler = new Http11NioProtocol();
        handler.setMaxHttpResponseHeaderSize(3333);
        handler.setMaxThreads(maxThreads);
        handler.setMinSpareThreads(fault.equals("capped spare count stored") ? Math.min(5, maxThreads) : 5);
        handler.setMaxQueueSize(73);
        handler.setMaxHttpRequestHeaderSize(4097);
        if (responseLimit > 0 || fault.equals("zero limit written")) {
            handler.setMaxHttpResponseHeaderSize(responseLimit);
        }
        handler.setMaxSwallowSize(8193);
        handler.setConnectionTimeout(1501);
        boolean swapped = fault.equals("accept count and connections swapped");
        handler.setMaxConnections(swapped ? 17 : 127);
        handler.setAcceptCount(swapped ? 127 : 17);
        handler.setProcessorCache(29);
        if (!fault.equals("keep-alive limit left out")) {
            handler.setMaxKeepAliveRequests(31);
        }
        return handler;
    }

    /** Writes the settings of the scenario to a handler whose response limit holds 3333, for one maximum and one limit. */
    private interface Writer {

        Http11NioProtocol write(int maxThreads, int responseLimit);

    }

    private static Http11NioProtocol boot(int maxThreads, int responseLimit) {
        Settings settings = new Settings();
        settings.tomcat.getThreads().setMax(maxThreads);
        settings.tomcat.setMaxHttpResponseHeaderSize(DataSize.ofBytes(responseLimit));
        Http11NioProtocol handler = new Http11NioProtocol();
        handler.setMaxHttpResponseHeaderSize(3333);
        apply(handler, settings.callbacks());
        return handler;
    }

    /** What the rows V06.1 to V06.4 read, for one writer. */
    private static String readings(Writer writer) throws Exception {
        Http11NioProtocol capped = writer.write(3, 6145);
        String line = "complete " + state(writer.write(41, 6145)) + "; zero response limit " + writer.write(41, 0).getMaxHttpResponseHeaderSize()
                + "; capped " + List.of(capped.getMaxThreads(), capped.getMinSpareThreads());
        capped.setMaxThreads(41);
        return line + ", then raised " + List.of(capped.getMaxThreads(), capped.getMinSpareThreads());
    }

    private static String faultyWrites() throws Exception {
        List<String> out = new ArrayList<>();
        out.add("Boot: " + readings(PublicCaller::boot));
        for (String fault : List.of("no fault", "accept count and connections swapped", "keep-alive limit left out", "zero limit written",
                "capped spare count stored")) {
            out.add(fault + ": " + readings((maxThreads, responseLimit) -> written(maxThreads, responseLimit, fault)));
        }
        return String.join(" | ", out);
    }

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "eleven settings":
                return complete();
            case "thread maximum 3":
                return cappedThreads();
            case "response limit zero over 3333":
                return zeroResponseLimit();
            case "thread maximum raised on the capped handler":
                return recovery();
            case "one callback at a time":
                return oneAtATime();
            case "the socket bound and released":
                return bound();
            case "an AJP handler":
                return ajp();
            case "zero and negative settings":
                return nonPositive();
            case "four faulty writers":
                return faultyWrites();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
