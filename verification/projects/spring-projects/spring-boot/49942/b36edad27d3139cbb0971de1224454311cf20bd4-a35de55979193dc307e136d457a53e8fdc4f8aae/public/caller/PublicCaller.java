import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.PatternSyntaxException;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.boot.actuate.endpoint.InvalidEndpointRequestException;
import org.springframework.boot.actuate.endpoint.SecurityContext;
import org.springframework.boot.actuate.endpoint.Show;
import org.springframework.boot.actuate.endpoint.invoke.convert.ConversionServiceParameterValueMapper;
import org.springframework.boot.actuate.endpoint.web.EndpointLinksResolver;
import org.springframework.boot.actuate.endpoint.web.EndpointMapping;
import org.springframework.boot.actuate.endpoint.web.EndpointMediaTypes;
import org.springframework.boot.actuate.endpoint.web.ExposableWebEndpoint;
import org.springframework.boot.actuate.endpoint.web.annotation.WebEndpointDiscoverer;
import org.springframework.boot.actuate.endpoint.web.servlet.WebMvcEndpointHandlerMapping;
import org.springframework.boot.actuate.env.EnvironmentEndpoint;
import org.springframework.boot.actuate.env.EnvironmentEndpoint.EnvironmentDescriptor;
import org.springframework.boot.actuate.env.EnvironmentEndpoint.PropertySourceDescriptor;
import org.springframework.boot.actuate.env.EnvironmentEndpoint.PropertyValueDescriptor;
import org.springframework.boot.actuate.env.EnvironmentEndpointWebExtension;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.HandlerMapping;
import org.springframework.web.servlet.mvc.method.RequestMappingInfo;

/**
 * Spring Boot #49942: an invalid regular expression given to the environment endpoint.
 *
 * Every history adds a {@code MapPropertySource} named {@code sample} with {@code demo.a=red} and {@code demo.b=blue} to
 * a {@code StandardEnvironment} and builds {@code new EnvironmentEndpoint(env, List.of(), Show.ALWAYS)}. A call either
 * returns a report, of which only the source named {@code sample} is read, or throws, and the thrown object is described
 * with its type, message, reason and cause separately.
 */
public class PublicCaller {

    /** One call: the filter pattern in, a report or a failure out. */
    interface Call {
        Object with(String pattern) throws Throwable;
    }

    public static String observe(String[] args) throws Throwable {
        EnvironmentEndpoint endpoint = endpoint();
        switch (args[0]) {
            case "bracket":
                return outcome(endpoint::environment, "[");
            case "group":
                return outcome(endpoint::environment, "(");
            case "anchored":
                return outcome(endpoint::environment, "^demo[.]a$");
            case "reuse":
                return outcome(endpoint::environment, "^demo[.]b$") + " | " + outcome(endpoint::environment, "[") + " | "
                        + outcome(endpoint::environment, "^demo[.]a$");
            case "web extension": {
                EnvironmentEndpointWebExtension extension = new EnvironmentEndpointWebExtension(endpoint, Show.ALWAYS, Set.of());
                Call call = (pattern) -> extension.environment(SecurityContext.NONE, pattern);
                return outcome(call, "[") + " | " + outcome(call, "^demo[.]a$");
            }
            case "mvc adapter": {
                Call call = mvc(endpoint);
                return outcome(call, "[") + " | " + outcome(call, "^demo[.]a$");
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    private static EnvironmentEndpoint endpoint() {
        StandardEnvironment environment = new StandardEnvironment();
        Map<String, Object> sample = new LinkedHashMap<>();
        sample.put("demo.a", "red");
        sample.put("demo.b", "blue");
        environment.getPropertySources().addLast(new MapPropertySource("sample", sample));
        return new EnvironmentEndpoint(environment, List.of(), Show.ALWAYS);
    }

    private static String outcome(Call call, String pattern) throws Throwable {
        String asked = "pattern " + Recorder.text(pattern) + ": ";
        Object result;
        try {
            result = call.with(pattern);
        }
        catch (RuntimeException failure) {
            return asked + "throws " + describe(failure);
        }
        return asked + "returns " + sample((EnvironmentDescriptor) result);
    }

    /** The properties of the source named {@code sample}, in the report's own order, each with its typed value. */
    private static String sample(EnvironmentDescriptor report) {
        List<String> found = new ArrayList<>();
        for (PropertySourceDescriptor source : report.getPropertySources()) {
            if (source.getName().equals("sample")) {
                List<String> properties = new ArrayList<>();
                for (Map.Entry<String, PropertyValueDescriptor> property : source.getProperties().entrySet()) {
                    properties.add(Recorder.text(property.getKey()) + "=" + Recorder.scalar(property.getValue().getValue()));
                }
                found.add("sample {" + String.join(", ", properties) + "}");
            }
        }
        return (found.size() == 1) ? found.get(0) : "sources named sample: " + found.size();
    }

    /** Type, message, reason and cause, each on its own; the parser's own pattern, description and index where there is one. */
    private static String describe(Throwable failure) {
        StringBuilder out = new StringBuilder(failure.getClass().getName());
        if (failure instanceof ResponseStatusException status) {
            out.append(" (a ResponseStatusException) with status ").append(status.getStatusCode()).append(" and reason ")
                .append(Recorder.text(String.valueOf(status.getReason())));
            Throwable cause = failure.getCause();
            return out.append("; cause ").append((cause != null) ? describe(cause) : "none").toString();
        }
        if (failure instanceof InvalidEndpointRequestException invalid) {
            out.append(" with message ").append(Recorder.text(String.valueOf(invalid.getMessage()))).append(" and reason ")
                .append(Recorder.text(String.valueOf(invalid.getReason())));
            Throwable cause = failure.getCause();
            return out.append("; cause ").append((cause != null) ? describe(cause) : "none").toString();
        }
        if (failure instanceof PatternSyntaxException syntax) {
            return out.append(" with getPattern() ").append(Recorder.text(String.valueOf(syntax.getPattern()))).append(", description ")
                .append(Recorder.text(String.valueOf(syntax.getDescription()))).append(" and index ").append(syntax.getIndex())
                .append("; cause ").append((failure.getCause() != null) ? failure.getCause().getClass().getName() : "none").toString();
        }
        return out.append(" with message ").append(Recorder.text(String.valueOf(failure.getMessage()))).toString();
    }

    /**
     * The handler Spring MVC would call for {@code GET /actuator/env}: the endpoint and its web extension are discovered
     * as an application's are, {@code WebMvcEndpointHandlerMapping} registers its handlers, and the one for that path is
     * called with a request double that carries the query parameter. No servlet container takes part.
     */
    private static Call mvc(EnvironmentEndpoint endpoint) throws Exception {
        AnnotationConfigApplicationContext context = new AnnotationConfigApplicationContext();
        context.registerBean("environmentEndpoint", EnvironmentEndpoint.class, () -> endpoint);
        context.registerBean("environmentEndpointWebExtension", EnvironmentEndpointWebExtension.class,
                () -> new EnvironmentEndpointWebExtension(endpoint, Show.ALWAYS, Set.of()));
        context.refresh();
        WebEndpointDiscoverer discoverer = new WebEndpointDiscoverer(context, new ConversionServiceParameterValueMapper(),
                EndpointMediaTypes.DEFAULT, List.of(), List.of(), List.of(), List.of(), List.of());
        Collection<ExposableWebEndpoint> endpoints = discoverer.getEndpoints();
        WebMvcEndpointHandlerMapping mapping = new WebMvcEndpointHandlerMapping(new EndpointMapping("/actuator"), endpoints,
                EndpointMediaTypes.DEFAULT, null, new EndpointLinksResolver(endpoints), false);
        mapping.afterPropertiesSet();
        List<HandlerMethod> matching = new ArrayList<>();
        for (Map.Entry<RequestMappingInfo, HandlerMethod> entry : mapping.getHandlerMethods().entrySet()) {
            RequestMappingInfo info = entry.getKey();
            if (info.getPatternValues().equals(Set.of("/actuator/env")) && info.getMethodsCondition().getMethods().equals(Set.of(RequestMethod.GET))) {
                matching.add(entry.getValue());
            }
        }
        if (matching.size() != 1) {
            throw new IllegalStateException("handlers for GET /actuator/env: " + matching.size());
        }
        Object handler = matching.get(0).getBean();
        Method handle = matching.get(0).getMethod();
        handle.setAccessible(true);
        return (pattern) -> {
            try {
                return handle.invoke(handler, request(pattern), null);
            }
            catch (InvocationTargetException thrown) {
                throw thrown.getCause();
            }
        };
    }

    /** {@code GET /actuator/env?pattern=...} as the handler reads it: no headers, no path variables, one parameter. */
    private static HttpServletRequest request(String pattern) {
        Map<String, String[]> parameters = new LinkedHashMap<>();
        parameters.put("pattern", new String[] { pattern });
        return Doubles.of(HttpServletRequest.class, "GET /actuator/env", (self, method, arguments) -> {
            switch (method.getName()) {
                case "getMethod":
                    return "GET";
                case "getParameterMap":
                    return parameters;
                case "getHeaderNames":
                case "getHeaders":
                    return Collections.emptyEnumeration();
                case "getContentLength":
                    return -1;
                case "getContentLengthLong":
                    return -1L;
                case "getAttribute":
                    return HandlerMapping.URI_TEMPLATE_VARIABLES_ATTRIBUTE.equals(arguments[0]) ? new LinkedHashMap<String, String>()
                            : null;
                default:
                    return Doubles.UNSET;
            }
        });
    }
}
