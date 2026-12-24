import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer;
import org.springframework.boot.webmvc.autoconfigure.WebMvcAutoConfiguration;
import org.springframework.web.servlet.handler.SimpleUrlHandlerMapping;
import org.springframework.web.servlet.resource.PathResourceResolver;
import org.springframework.web.servlet.resource.ResourceHttpRequestHandler;

public class LostResolver {
    static class OwnResolver extends PathResourceResolver {
    }

    public static void main(String[] args) {
        ResourceHandlerRegistrationCustomizer own = registration -> registration.resourceChain(false).addResolver(new OwnResolver());
        for (boolean enabled : new boolean[] {false, true}) {
            new WebApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(WebMvcAutoConfiguration.class))
                    .withPropertyValues("spring.web.resources.chain.enabled=" + enabled)
                    .withBean("own", ResourceHandlerRegistrationCustomizer.class, () -> own)
                    .run(context -> {
                        var mapping = context.getBean("resourceHandlerMapping", SimpleUrlHandlerMapping.class);
                        var handler = (ResourceHttpRequestHandler) mapping.getHandlerMap().get("/**");
                        System.out.println("chain.enabled=" + enabled + ": "
                                + handler.getResourceResolvers().stream().map(resolver -> resolver.getClass().getSimpleName()).toList());
                    });
        }
    }
}
