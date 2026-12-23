import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.context.PropertyPlaceholderAutoConfiguration;
import org.springframework.boot.http.converter.autoconfigure.HttpMessageConvertersAutoConfiguration;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.boot.web.server.WebServerFactoryCustomizerBeanPostProcessor;
import org.springframework.boot.web.server.servlet.MockServletWebServerFactory;
import org.springframework.boot.web.server.servlet.ServletWebServerFactory;
import org.springframework.boot.webmvc.autoconfigure.DispatcherServletAutoConfiguration;
import org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer;
import org.springframework.boot.webmvc.autoconfigure.WebMvcAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.io.Resource;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistration;
import org.springframework.web.servlet.handler.SimpleUrlHandlerMapping;
import org.springframework.web.servlet.resource.ResourceHttpRequestHandler;
import org.springframework.web.servlet.resource.ResourceResolver;
import org.springframework.web.servlet.resource.ResourceResolverChain;

/**
 * Spring Boot #52871: which resource customizers Spring MVC's auto-configuration calls, in which order, and what the
 * two finished resource handlers keep of them.
 *
 * Each context holds the four auto-configurations of the pinned test and its mock servlet factory configuration. A
 * customizer writes its label and the registration it was handed, numbered by identity in the order first seen, and
 * then makes its setting. The sequence in which the beans are registered is the caller's, and the trace is what the
 * context did. No socket is opened: the one row that asks for a file uses MockMvc.
 */
public class PublicCaller {

    static final Instant MODIFIED = Instant.parse("2026-01-02T03:04:05Z");

    /** What the customizers of one context were called with, in call order. */
    static final class Trace {

        private final List<String> calls = new ArrayList<>();

        private final List<Object> registrations = new ArrayList<>();

        void called(String label, Object registration) {
            int number = 0;
            while (number < this.registrations.size() && this.registrations.get(number) != registration) {
                number++;
            }
            if (number == this.registrations.size()) {
                this.registrations.add(registration);
            }
            this.calls.add(label + (number + 1));
        }

    }

    /** Sets the timestamp flag, as customizers A and B of the brief do. */
    record Flag(Trace trace, String label, int order, boolean lastModified) implements ResourceHandlerRegistrationCustomizer, Ordered {

        @Override
        public void customize(ResourceHandlerRegistration registration) {
            this.trace.called(this.label, registration);
            registration.setUseLastModified(this.lastModified);
        }

        @Override
        public int getOrder() {
            return this.order;
        }

    }

    /** Puts a resolver of the application's own into the chain of each registration. */
    record OwnChain(Trace trace, String label, int order) implements ResourceHandlerRegistrationCustomizer, Ordered {

        @Override
        public void customize(ResourceHandlerRegistration registration) {
            this.trace.called(this.label, registration);
            registration.resourceChain(true).addResolver(new OwnResolver());
        }

        @Override
        public int getOrder() {
            return this.order;
        }

    }

    /** Leaves every request to the next resolver. Only its presence is read. */
    static final class OwnResolver implements ResourceResolver {

        @Override
        public Resource resolveResource(HttpServletRequest request, String path, List<? extends Resource> locations,
                ResourceResolverChain chain) {
            return chain.resolveResource(request, path, locations);
        }

        @Override
        public String resolveUrlPath(String path, List<? extends Resource> locations, ResourceResolverChain chain) {
            return chain.resolveUrlPath(path, locations);
        }

    }

    /** The configuration of the pinned WebMvcAutoConfigurationTests. */
    @Configuration(proxyBeanMethods = false)
    static class MockServletFactory {

        @Bean
        ServletWebServerFactory webServerFactory() {
            return new MockServletWebServerFactory();
        }

        @Bean
        static WebServerFactoryCustomizerBeanPostProcessor servletWebServerCustomizerBeanPostProcessor() {
            return new WebServerFactoryCustomizerBeanPostProcessor();
        }

    }

    private static WebApplicationContextRunner runner(boolean chain) {
        return new WebApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(WebMvcAutoConfiguration.class, DispatcherServletAutoConfiguration.class,
                    HttpMessageConvertersAutoConfiguration.class, PropertyPlaceholderAutoConfiguration.class))
            .withUserConfiguration(MockServletFactory.class)
            .withPropertyValues("spring.web.resources.chain.enabled=" + chain);
    }

    private static WebApplicationContextRunner with(WebApplicationContextRunner runner, String name,
            ResourceHandlerRegistrationCustomizer customizer, boolean primary) {
        return runner.withBean(name, ResourceHandlerRegistrationCustomizer.class, () -> customizer,
                (definition) -> definition.setPrimary(primary));
    }

    /** Registers B and then A, whatever their orders. */
    private static WebApplicationContextRunner bThenA(WebApplicationContextRunner runner, Trace trace, int orderOfB, boolean primaryA) {
        return with(with(runner, "customizerB", new Flag(trace, "B", orderOfB, false), false), "customizerA",
                new Flag(trace, "A", 10, true), primaryA);
    }

    interface Reading {

        String of(WebApplicationContext context) throws Exception;

    }

    /** Starts the context and reads it, or gives the types of the failure's causes and the message of the last one. */
    private static String observed(WebApplicationContextRunner runner, Trace trace, Reading reading) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> {
            Throwable failure = context.getStartupFailure();
            if (failure == null) {
                answer.set("started, customize called " + trace.calls + ", "
                        + reading.of(context.getSourceApplicationContext()));
                return;
            }
            List<String> causes = new ArrayList<>();
            Throwable last = failure;
            for (Throwable cause = failure; cause != null && causes.size() < 16; cause = cause.getCause()) {
                causes.add(cause.getClass().getSimpleName());
                last = cause;
            }
            answer.set("failed to start, customize called " + trace.calls + ", causes " + causes + ", the last says: " + last.getMessage());
        });
        return answer.get();
    }

    /** The timestamp flag and the resolvers, in order, of the finished handler of each default pattern. */
    private static String handlers(WebApplicationContext context) {
        SimpleUrlHandlerMapping mapping = context.getBean("resourceHandlerMapping", SimpleUrlHandlerMapping.class);
        List<String> found = new ArrayList<>();
        for (String pattern : List.of("/webjars/**", "/**")) {
            ResourceHttpRequestHandler handler = (ResourceHttpRequestHandler) mapping.getHandlerMap().get(pattern);
            List<String> resolvers = new ArrayList<>();
            for (ResourceResolver resolver : handler.getResourceResolvers()) {
                resolvers.add(resolver.getClass().getSimpleName());
            }
            found.add(pattern + " has useLastModified=" + handler.isUseLastModified() + " and " + resolvers);
        }
        return String.join(", ", found);
    }

    /** Asks for one static file, and then again on condition that it changed since its own modification time. */
    private static String responses(WebApplicationContext context) throws Exception {
        MockMvc mvc = MockMvcBuilders.webAppContextSetup(context).build();
        MockHttpServletResponse first = mvc.perform(MockMvcRequestBuilders.get("/note.txt")).andReturn().getResponse();
        MockHttpServletResponse second = mvc
            .perform(MockMvcRequestBuilders.get("/note.txt").header("If-Modified-Since", "Fri, 02 Jan 2026 03:04:05 GMT"))
            .andReturn()
            .getResponse();
        return "GET gives " + first.getStatus() + " '" + first.getContentAsString() + "' with Last-Modified "
                + first.getHeader("Last-Modified") + ", and with If-Modified-Since " + second.getStatus();
    }

    private static Path files() throws Exception {
        Path folder = Files.createTempDirectory("static");
        Path note = Files.writeString(folder.resolve("note.txt"), "note");
        Files.setLastModifiedTime(note, FileTime.from(MODIFIED));
        return folder;
    }

    public static String observe(String[] args) throws Exception {
        Trace trace = new Trace();
        switch (args[0]) {
            case "B then A":
                return observed(bThenA(runner(false), trace, Integer.parseInt(args[1]), false), trace, PublicCaller::handlers);
            case "B alone":
                return observed(with(runner(false), "customizerB", new Flag(trace, "B", 20, false), false), trace, PublicCaller::handlers);
            case "B and the chain":
                return observed(with(runner(true), "customizerB", new Flag(trace, "B", 20, false), false), trace, PublicCaller::handlers);
            case "B then a primary A":
                return observed(bThenA(runner(false), trace, 20, true), trace, PublicCaller::handlers);
            case "a primary B and the chain":
                return observed(with(runner(true), "customizerB", new Flag(trace, "B", 20, false), true), trace, PublicCaller::handlers);
            case "own resolver alone":
                return observed(with(runner(false), "customizerC", new OwnChain(trace, "C", 10), false), trace, PublicCaller::handlers);
            case "own resolver, primary, and the chain":
                return observed(with(runner(true), "customizerC", new OwnChain(trace, "C", 10), true), trace, PublicCaller::handlers);
            case "own resolver and the chain": {
                Trace last = new Trace();
                return "order 10: " + observed(with(runner(true), "customizerC", new OwnChain(trace, "C", 10), false), trace, PublicCaller::handlers)
                        + "; lowest precedence: " + observed(with(runner(true), "customizerC",
                                new OwnChain(last, "C", Ordered.LOWEST_PRECEDENCE), false), last, PublicCaller::handlers);
            }
            case "responses": {
                String location = "spring.web.resources.static-locations=" + files().toUri();
                Trace reversed = new Trace();
                return "B last: " + observed(bThenA(runner(false).withPropertyValues(location), trace, 20, false), trace, PublicCaller::responses)
                        + "; A last: " + observed(bThenA(runner(false).withPropertyValues(location), reversed, 5, false), reversed, PublicCaller::responses);
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
