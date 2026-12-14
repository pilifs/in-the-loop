import org.springframework.http.server.observation.ServerRequestObservationContext;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

// EW-1. Both callers compile this factory against their own pinned modules.
final class ServletFixture {
    final MockHttpServletRequest request;
    final MockHttpServletResponse response;
    final ServerRequestObservationContext context;

    ServletFixture() {
        request = new MockHttpServletRequest("GET", "/orders/7");
        response = new MockHttpServletResponse();
        context = new ServerRequestObservationContext(request, response);
    }
}
