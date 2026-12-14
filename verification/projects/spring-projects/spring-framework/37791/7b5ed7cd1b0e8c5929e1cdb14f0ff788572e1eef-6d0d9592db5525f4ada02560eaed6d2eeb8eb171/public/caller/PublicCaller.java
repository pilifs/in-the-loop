import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import org.springframework.web.context.request.ServletWebRequest;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

public class PublicCaller {
    @RestController
    public static class Controller {
        @GetMapping("/")
        public String getBody() { return "OK"; }
    }

    private static final class Action {
        final Thread caller = Thread.currentThread();
        final IllegalStateException failure = new IllegalStateException("result action");
        final MockMvc mvc;
        MockHttpServletRequest request;
        boolean current;
        int calls;

        Action(boolean fail) {
            mvc = MockMvcBuilders.standaloneSetup(new Controller()).alwaysDo(result -> {
                calls++;
                request = result.getRequest();
                current = Thread.currentThread() == caller
                        && boundTo(RequestContextHolder.getRequestAttributes(), request);
                if (fail) throw failure;
            }).build();
        }

        String perform() throws Exception {
            String result;
            try {
                var response = mvc.perform(get("/")).andReturn().getResponse();
                result = response.getStatus() + " " + response.getContentAsString();
            } catch (IllegalStateException e) {
                result = e.getClass().getName() + " same=" + (e == failure) + " cause=" + e.getCause();
            }
            return "calls=" + calls + " current=" + current + " result=" + result;
        }
    }

    private static boolean boundTo(RequestAttributes attributes, MockHttpServletRequest request) {
        return attributes instanceof ServletRequestAttributes a && a.getRequest() == request;
    }

    private static String binding(ServletWebRequest sentinel, MockHttpServletRequest first) {
        var actual = RequestContextHolder.getRequestAttributes();
        if (actual == null) return "absent";
        if (actual == sentinel) return "sentinel";
        return boundTo(actual, first) ? "first" : "other";
    }

    public static String observe(String[] args) throws Exception {
        try {
            var first = new Action(!args[0].equals("3"));
            var second = args[0].equals("4") ? new Action(false) : null;
            var sentinel = new ServletWebRequest(new MockHttpServletRequest());
            if (args[0].equals("2")) RequestContextHolder.resetRequestAttributes();
            else RequestContextHolder.setRequestAttributes(sentinel);

            String result = first.perform();
            result += " after=" + binding(sentinel, first.request);
            if (second != null) {
                result += " / " + second.perform() + " distinct=" + (second.request != first.request)
                        + " after=" + binding(sentinel, first.request);
            }
            return result;
        } finally {
            RequestContextHolder.resetRequestAttributes();
        }
    }
}
