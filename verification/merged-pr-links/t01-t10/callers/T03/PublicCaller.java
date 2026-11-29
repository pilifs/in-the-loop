package campaign;

import java.time.Duration;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.session.autoconfigure.SessionAutoConfiguration;
import org.springframework.boot.session.autoconfigure.SessionTimeout;
import org.springframework.boot.test.context.runner.ReactiveWebApplicationContextRunner;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.boot.web.server.autoconfigure.ServerProperties;
import org.springframework.context.ApplicationContext;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

public class PublicCaller {
    static void observeProvider(ApplicationContext ctx, SessionTimeout customer) {
        Evidence.field("count", ctx.getBeansOfType(SessionTimeout.class).size());
        try {
            SessionTimeout selected = ctx.getBean(SessionTimeout.class);
            Evidence.field("lookup", selected == customer ? "user" : "other");
            Evidence.field("seconds", selected.getTimeout().getSeconds());
        }
        catch (NoUniqueBeanDefinitionException e) { Evidence.field("lookup", e.getClass().getSimpleName()); }
    }

    public static void observe(int id) {
        var configurations = AutoConfigurations.of(SessionAutoConfiguration.class);
        var war = new WebApplicationContextRunner().withConfiguration(configurations)
            .withBean(CookieSerializer.class, DefaultCookieSerializer::new)
            .withPropertyValues("server.servlet.session.timeout=2m");
        SessionTimeout customer = () -> Duration.ofSeconds(id == 2 ? 9 : 4);
        if (id == 3) {
            for (boolean session : new boolean[]{true, false}) {
                var runner = session ? war.withPropertyValues("spring.session.timeout=1m") : war;
                runner.run(ctx -> {
                    String key = session ? "withSession" : "onlyServer";
                    var duration = ctx.getBean(SessionTimeout.class).getTimeout();
                    Evidence.field(key, duration == null ? null : duration.getSeconds());
                    Evidence.field(key + "Count", ctx.getBeansOfType(SessionTimeout.class).size());
                });
            }
        }
        else if (id == 4) {
            new ReactiveWebApplicationContextRunner().withConfiguration(configurations)
                .withPropertyValues("spring.session.timeout=1m", "server.servlet.session.timeout=2m")
                .withBean(ServerProperties.class, ServerProperties::new)
                .withBean("customerTimeout", SessionTimeout.class, () -> customer)
                .run(ctx -> observeProvider(ctx, customer));
        }
        else war.withPropertyValues("spring.session.timeout=1m")
                .withBean("customerTimeout", SessionTimeout.class, () -> customer)
                .run(ctx -> observeProvider(ctx, customer));
    }
}
