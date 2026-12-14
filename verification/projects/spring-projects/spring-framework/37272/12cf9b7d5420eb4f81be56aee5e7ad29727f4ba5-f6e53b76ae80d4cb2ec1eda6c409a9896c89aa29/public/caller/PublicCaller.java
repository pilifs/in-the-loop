import org.springframework.http.server.PathContainer;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.HandlerMapping;
import org.springframework.web.util.pattern.PathPattern;
import org.springframework.web.util.pattern.PathPatternParser;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

public class PublicCaller {
    @RestController
    public static class Books {
        @GetMapping("/books/{id}")
        public String book(@PathVariable("id") String id) { return id; }
    }

    public static String observe(String[] args) throws Exception {
        var mvc = MockMvcBuilders.standaloneSetup(new Books())
                .setPatternParser(args[0].equals("3") ? null : new PathPatternParser()).build();
        var result = mvc.perform(get(args[0].equals("2") ? "/books/8" : "/books/7")).andReturn();
        var request = result.getRequest();
        var response = result.getResponse();
        Object text = request.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        Object parsed = request.getAttribute(HandlerMapping.class.getName() + ".bestMatchingPathPattern");
        String read = "status=" + response.getStatus() + " body=" + response.getContentAsString()
                + " text=" + (text instanceof String ? text : "missing-string");
        if (parsed == null) return read + " parsed=absent";
        if (!(parsed instanceof PathPattern route)) return read + " parsed=" + parsed.getClass().getName();

        read += " parsed=PathPattern(" + route.getPatternString() + ")";
        if (args[0].equals("4")) {
            var otherBook = route.matchAndExtract(PathContainer.parsePath("/books/9"));
            var otherRoute = route.matchAndExtract(PathContainer.parsePath("/authors/9"));
            read += " book=" + (otherBook == null ? null : otherBook.getUriVariables())
                    + " authors=" + (otherRoute == null ? null : otherRoute.getUriVariables());
        }
        return read;
    }
}
