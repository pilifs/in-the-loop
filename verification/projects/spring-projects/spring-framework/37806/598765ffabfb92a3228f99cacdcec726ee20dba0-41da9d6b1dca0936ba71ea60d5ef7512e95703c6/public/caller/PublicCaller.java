import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

import org.springframework.http.converter.StringHttpMessageConverter;
import org.springframework.mock.web.MockAsyncContext;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.web.servlet.function.HandlerFilterFunction;
import org.springframework.web.servlet.function.HandlerFunction;
import org.springframework.web.servlet.function.RouterFunctions;
import org.springframework.web.servlet.function.ServerRequest;
import org.springframework.web.servlet.function.ServerResponse;
import org.springframework.web.servlet.function.support.HandlerFunctionAdapter;
import reactor.core.publisher.Sinks;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        var request = new MockHttpServletRequest("GET", "/");
        var response = new MockHttpServletResponse();
        request.setAsyncSupported(true);
        request.setAttribute(RouterFunctions.REQUEST_ATTRIBUTE,
                ServerRequest.create(request, List.of(new StringHttpMessageConverter())));

        var adapter = new HandlerFunctionAdapter();
        Sinks.One<String> body = Sinks.one();
        var failure = new IllegalArgumentException(args[0].equals("2") ? "late" : "bad");
        Predicate<Throwable> match = args[0].equals("4")
                ? IllegalStateException.class::isInstance : IllegalArgumentException.class::isInstance;
        var calls = new AtomicInteger();
        HandlerFunction<ServerResponse> handler = HandlerFilterFunction.<ServerResponse>ofErrorHandler(
                match, (error, ignored) -> {
                    calls.incrementAndGet();
                    return ServerResponse.badRequest().render("error", Map.of("reason", error.getMessage()));
                }).apply(ignored -> ServerResponse.ok().body(body.asMono()));

        var first = adapter.handle(request, response, handler);
        String initial = "initialNull=" + (first == null);
        if (args[0].equals("3")) body.emitEmpty(Sinks.EmitFailureHandler.FAIL_FAST);
        else body.emitError(failure, Sinks.EmitFailureHandler.FAIL_FAST);

        // This synchronous signal has returned. No timed wait stands in for dispatch.
        String path = ((MockAsyncContext) request.getAsyncContext()).getDispatchedPath();
        String result = "skipped";
        if (path != null) {
            try {
                var view = adapter.handle(request, response, handler);
                result = view == null ? "null" : "view=" + view.getViewName()
                        + " reason=" + view.getModel().get("reason");
            } catch (Exception e) {
                Throwable cause = e.getCause();
                result = e.getClass().getName() + " same=" + (e == failure)
                        + " cause=" + (cause == null ? "null" : cause.getClass().getName())
                        + " causeSame=" + (cause == failure);
            }
        }
        return initial + " dispatch=" + path + " resume=" + result
                + " status=" + response.getStatus() + " fallback=" + calls.get();
    }
}
