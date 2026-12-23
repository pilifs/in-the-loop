import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.beans.BeanUtils;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.session.autoconfigure.SessionAutoConfiguration;
import org.springframework.boot.session.data.redis.autoconfigure.SessionDataRedisAutoConfiguration;
import org.springframework.boot.test.context.assertj.AssertableReactiveWebApplicationContext;
import org.springframework.boot.test.context.runner.ReactiveWebApplicationContextRunner;
import org.springframework.boot.webflux.autoconfigure.WebSessionIdResolverAutoConfiguration;
import org.springframework.core.type.AnnotationMetadata;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.session.ReactiveMapSessionRepository;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.Session;
import org.springframework.web.server.WebSession;
import org.springframework.web.server.session.WebSessionManager;

/**
 * Spring Boot #52898: the reactive Redis configuration becomes a static nested class.
 *
 * Each history starts one reactive web context with the three auto-configurations the brief names and a recording
 * double for the Redis connection factory. It reads what Spring says of the nested class, the repository the context
 * chose and the timeout a new, unsaved session gets, through the repository or through WebFlux. Every call on the
 * connection factory is recorded, so an attempt to reach Redis would show. No session is saved and no response is
 * committed.
 */
public class PublicCaller {

    private static final Duration LIMIT = Duration.ofSeconds(5);

    private static final String SERVER_TIMEOUT = "server.reactive.session.timeout=2m";

    /** The nested class of the auto-configuration, taken from its declared classes: it is not public. */
    private static Class<?> nested() {
        for (Class<?> member : SessionDataRedisAutoConfiguration.class.getDeclaredClasses()) {
            if (member.getSimpleName().equals("ReactiveRedisSessionConfiguration")) {
                return member;
            }
        }
        throw new AssertionError("no nested class ReactiveRedisSessionConfiguration");
    }

    private static String independence() {
        return "isIndependent " + AnnotationMetadata.introspect(nested()).isIndependent();
    }

    private static ReactiveRedisConnectionFactory factory(List<String> calls) {
        return Doubles.of(ReactiveRedisConnectionFactory.class, "factory", (self, method, arguments) -> {
            calls.add(method.getName());
            return Doubles.UNSET;
        });
    }

    private static ReactiveWebApplicationContextRunner runner(String... properties) {
        return new ReactiveWebApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(WebSessionIdResolverAutoConfiguration.class,
                    SessionDataRedisAutoConfiguration.class, SessionAutoConfiguration.class))
            .withPropertyValues(properties);
    }

    private interface Reading {
        String read(AssertableReactiveWebApplicationContext context) throws Exception;
    }

    private static String in(ReactiveWebApplicationContextRunner runner, Reading reading) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : reading.read(context)));
        return answer.get();
    }

    private static String repositories(AssertableReactiveWebApplicationContext context) {
        List<String> types = new ArrayList<>();
        context.getBeansOfType(ReactiveSessionRepository.class).values()
            .forEach((repository) -> types.add(repository.getClass().getName()));
        return "ReactiveSessionRepository beans " + types;
    }

    private static String seconds(Duration duration) {
        return duration.getSeconds() + " s and " + duration.getNano() + " ns";
    }

    /** The interval of a new session of the context's one repository, created through the public interface. */
    private static String newSession(AssertableReactiveWebApplicationContext context) {
        ReactiveSessionRepository<?> repository = context.getBean(ReactiveSessionRepository.class);
        Session session = repository.createSession().block(LIMIT);
        return "a new session's interval is " + seconds(session.getMaxInactiveInterval());
    }

    private static MockServerWebExchange exchange() {
        return MockServerWebExchange.from(MockServerHttpRequest.get("/").build());
    }

    /** The idle time of a new WebFlux session of the context's own session manager. */
    private static String webSession(AssertableReactiveWebApplicationContext context) {
        WebSession session = context.getBean(WebSessionManager.class).getSession(exchange()).block(LIMIT);
        return "a new WebFlux session's idle time is " + seconds(session.getMaxIdleTime());
    }

    private static String calls(List<String> calls) {
        return "calls on the connection factory " + calls;
    }

    public static String observe(String[] args) throws Exception {
        List<String> calls = Collections.synchronizedList(new ArrayList<>());
        ReactiveRedisConnectionFactory factory = factory(calls);
        switch (args[0]) {
            case "independence and a new session":
                return independence() + "; " + in(runner("spring.session.timeout=" + args[1], SERVER_TIMEOUT)
                    .withBean(ReactiveRedisConnectionFactory.class, () -> factory),
                        (context) -> repositories(context) + "; " + newSession(context) + "; " + calls(calls));
            case "no connection factory":
                return in(runner("spring.session.timeout=45s", SERVER_TIMEOUT),
                        (context) -> "the context started; " + repositories(context) + "; WebSessionManager beans "
                                + context.getBeansOfType(WebSessionManager.class).size());
            case "server timeout alone":
                return in(runner(SERVER_TIMEOUT).withBean(ReactiveRedisConnectionFactory.class, () -> factory),
                        (context) -> repositories(context) + "; " + newSession(context) + "; " + webSession(context)
                                + "; " + calls(calls));
            case "both timeouts through WebFlux":
                return in(runner("spring.session.timeout=45s", SERVER_TIMEOUT)
                    .withBean(ReactiveRedisConnectionFactory.class, () -> factory),
                        (context) -> webSession(context) + "; the exchange's own default store gives "
                                + seconds(exchange().getSession().block(LIMIT).getMaxIdleTime()) + "; "
                                + calls(calls));
            case "what the nested bean was created with":
                return in(runner("spring.session.timeout=45s", SERVER_TIMEOUT)
                    .withBean(ReactiveRedisConnectionFactory.class, () -> factory), (context) -> {
                        String[] names = context.getBeanNamesForType(nested());
                        List<String> dependencies = new ArrayList<>();
                        for (String name : names) {
                            for (String dependency : context.getBeanFactory().getDependenciesForBean(name)) {
                                dependencies.add(context.getType(dependency).getName());
                            }
                        }
                        return "beans of the nested class " + names.length + "; created with " + dependencies;
                    });
            case "construct the nested class alone":
                try {
                    Object created = BeanUtils.instantiateClass(nested());
                    return "created an instance of the nested class: " + (created.getClass() == nested());
                }
                catch (RuntimeException ex) {
                    return ex.getClass().getName() + " caused by "
                            + ((ex.getCause() != null) ? ex.getCause().getClass().getName() : "nothing");
                }
            case "a repository of the application": {
                ReactiveMapSessionRepository supplied = new ReactiveMapSessionRepository(new ConcurrentHashMap<>());
                return in(runner("spring.session.timeout=45s", SERVER_TIMEOUT)
                    .withBean(ReactiveRedisConnectionFactory.class, () -> factory)
                    .withBean("supplied", ReactiveSessionRepository.class, () -> supplied),
                        (context) -> repositories(context) + "; it is the supplied one "
                                + (context.getBean(ReactiveSessionRepository.class) == supplied)
                                + "; beans of the nested class " + context.getBeanNamesForType(nested()).length + "; "
                                + newSession(context) + "; " + calls(calls));
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
