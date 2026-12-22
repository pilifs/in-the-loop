import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;

import org.springframework.aop.TargetSource;
import org.springframework.aop.framework.ProxyFactory;
import org.springframework.boot.actuate.context.properties.ConfigurationPropertiesReportEndpoint;
import org.springframework.boot.actuate.context.properties.ConfigurationPropertiesReportEndpoint.ConfigurationPropertiesBeanDescriptor;
import org.springframework.boot.actuate.endpoint.Show;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import sample.settings.First;
import sample.settings.Foo;
import sample.settings.Second;
import sample.settings.Swappable;
import sample.settings.Third;
import sample.settings.Unresolvable;

/**
 * Spring Boot #50273: a configuration properties bean behind a class-based Spring AOP proxy, as the configprops report
 * shows it.
 *
 * Each history starts an {@code ApplicationContextRunner} with {@code @EnableConfigurationProperties}, a bean named
 * {@code foo} bound to the prefix {@code foo} and {@code new ConfigurationPropertiesReportEndpoint(List.of(),
 * Show.ALWAYS)}, and reads {@code configurationProperties().getContexts().get(context.getId()).getBeans()}. A map is
 * printed with its keys sorted and every value typed, nested maps included, so nothing is left out or merged.
 */
public class PublicCaller {

    private static final String[] AOP_KEYS = { "targetSource", "exposeProxy", "preFiltered" };

    public static String observe(String[] args) {
        switch (args[0]) {
            case "proxy fern":
                return foo(OneProxy.class, "foo.name=fern", PublicCaller::withAopKeys);
            case "proxy elm":
                return foo(OneProxy.class, "foo.name=elm", PublicCaller::withAopKeys);
            case "plain":
                return foo(Plain.class, "foo.name=fern", PublicCaller::withAopKeys);
            case "two proxies": {
                List<Map<String, Object>> maps = new ArrayList<>();
                String wrapped = foo(TwoProxies.class, "foo.name=fern", (map) -> {
                    maps.add(map);
                    return withAopKeys(map);
                });
                String plain = foo(Plain.class, "foo.name=fern", (map) -> {
                    maps.add(map);
                    return "foo " + render(map);
                });
                return "two proxies: " + wrapped + " | plain: " + plain + " | the two maps are equal: "
                        + ((maps.size() == 2) ? String.valueOf(maps.get(0).equals(maps.get(1))) : "not read");
            }
            case "unresolvable":
                return foo(NoTarget.class, null, PublicCaller::withAopKeys);
            case "swap":
                return swap();
            case "bean order":
                return beanOrder();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    private static ApplicationContextRunner runner() {
        return new ApplicationContextRunner().withBean(ConfigurationPropertiesReportEndpoint.class,
                () -> new ConfigurationPropertiesReportEndpoint(List.of(), Show.ALWAYS));
    }

    private static Map<String, ConfigurationPropertiesBeanDescriptor> beans(AssertableApplicationContext context) {
        return context.getBean(ConfigurationPropertiesReportEndpoint.class)
            .configurationProperties()
            .getContexts()
            .get(context.getId())
            .getBeans();
    }

    /** Starts one context and reads the properties map the report gives for the bean named foo. */
    private static String foo(Class<?> configuration, String property, Function<Map<String, Object>, String> reading) {
        String[] result = new String[1];
        ApplicationContextRunner runner = runner().withUserConfiguration(configuration);
        if (property != null) {
            runner = runner.withPropertyValues(property);
        }
        runner.run((context) -> {
            if (context.getStartupFailure() != null) {
                result[0] = Starts.failure(context.getStartupFailure());
                return;
            }
            ConfigurationPropertiesBeanDescriptor foo = beans(context).get("foo");
            result[0] = (foo != null) ? reading.apply(foo.getProperties()) : "no bean named foo in the report";
        });
        return result[0];
    }

    private static String withAopKeys(Map<String, Object> map) {
        StringBuilder out = new StringBuilder("foo " + render(map) + "; AOP keys:");
        for (String key : AOP_KEYS) {
            out.append(" ").append(key).append(map.containsKey(key) ? " present" : " absent");
        }
        return out.toString();
    }

    /**
     * A proxy whose target the application replaces between two reads. Each read says what the report shows and how
     * often the target source handed a target out and got one back during that read alone.
     */
    private static String swap() {
        String[] result = new String[1];
        runner().withUserConfiguration(SwappableTarget.class).withPropertyValues("foo.name=fern").run((context) -> {
            if (context.getStartupFailure() != null) {
                result[0] = Starts.failure(context.getStartupFailure());
                return;
            }
            Swappable source = context.getBean(Swappable.class);
            source.countsThenReset();
            String first = render(beans(context).get("foo").getProperties()) + " (" + source.countsThenReset() + ")";
            Foo next = new Foo();
            next.setName("elm");
            next.getBar().setName("654321");
            source.swap(next);
            String second = render(beans(context).get("foo").getProperties()) + " (" + source.countsThenReset() + ")";
            result[0] = "first read: foo " + first + " | after the swap: foo " + second;
        });
        return result[0];
    }

    /** Three settings beans registered as first, second, third: the keys of the report in the order the report has them. */
    private static String beanOrder() {
        String[] result = new String[1];
        runner().withUserConfiguration(Enabled.class)
            .withBean("first", First.class, First::new)
            .withBean("second", Second.class, Second::new)
            .withBean("third", Third.class, Third::new)
            .run((context) -> {
                if (context.getStartupFailure() != null) {
                    result[0] = Starts.failure(context.getStartupFailure());
                    return;
                }
                Map<String, ConfigurationPropertiesBeanDescriptor> beans = beans(context);
                result[0] = "registered first, second, third; report keys in the report's order: " + new ArrayList<>(beans.keySet())
                        + "; first " + render(beans.get("first").getProperties());
            });
        return result[0];
    }

    /** Keys sorted; a text in quotes, a map in braces, a list in brackets, anything else with its class. */
    static String render(Object value) {
        if (value == null) {
            return "null";
        }
        if (value instanceof Map<?, ?> map) {
            TreeMap<String, String> sorted = new TreeMap<>();
            map.forEach((key, item) -> sorted.put(Recorder.text(String.valueOf(key)), render(item)));
            List<String> parts = new ArrayList<>();
            sorted.forEach((key, item) -> parts.add(key + "=" + item));
            return "{" + String.join(", ", parts) + "}";
        }
        if (value instanceof List<?> list) {
            List<String> parts = new ArrayList<>();
            list.forEach((item) -> parts.add(render(item)));
            return "[" + String.join(", ", parts) + "]";
        }
        if (value instanceof String text) {
            return "\"" + Recorder.text(text) + "\"";
        }
        if (value instanceof Boolean) {
            return value.toString();
        }
        return value.getClass().getName() + "(" + Recorder.text(String.valueOf(value)) + ")";
    }

    private static Foo proxy(Object target) {
        ProxyFactory factory = new ProxyFactory(target);
        factory.setProxyTargetClass(true);
        return (Foo) factory.getProxy();
    }

    private static Foo proxy(TargetSource source) {
        ProxyFactory factory = new ProxyFactory();
        factory.setProxyTargetClass(true);
        factory.setTargetSource(source);
        return (Foo) factory.getProxy();
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class Enabled {
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class Plain {

        @Bean
        @ConfigurationProperties("foo")
        Foo foo() {
            return new Foo();
        }
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class OneProxy {

        @Bean
        @ConfigurationProperties("foo")
        Foo foo() {
            return proxy(new Foo());
        }
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class TwoProxies {

        @Bean
        @ConfigurationProperties("foo")
        Foo foo() {
            return proxy((Object) proxy(new Foo()));
        }
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class NoTarget {

        @Bean
        @ConfigurationProperties("foo")
        Foo foo() {
            return proxy(new Unresolvable());
        }
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties
    static class SwappableTarget {

        @Bean
        Swappable source() {
            return new Swappable(new Foo());
        }

        @Bean
        @ConfigurationProperties("foo")
        Foo foo(Swappable source) {
            return proxy(source);
        }
    }
}
