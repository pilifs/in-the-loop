import java.util.List;
import java.util.Map;
import org.springframework.boot.Banner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;

public class RenamedList {
    public static void main(String[] args) {
        start("comma list", Map.of("spring.liquibase.labels", "a,b"));
        start("YAML list", Map.of("spring.liquibase.labels[0]", "a", "spring.liquibase.labels[1]", "b"));
    }

    private static void start(String kind, Map<String, Object> settings) {
        SpringApplication application = new SpringApplication(RenamedList.class);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setBannerMode(Banner.Mode.OFF);
        application.setLogStartupInfo(false);
        application.setDefaultProperties(settings);
        try (var context = application.run()) {
            Binder binder = Binder.get(context.getEnvironment());
            System.out.println(kind + ": old key " + binder.bind("spring.liquibase.labels", Bindable.listOf(String.class)).orElse(List.of())
                    + ", new key " + binder.bind("spring.liquibase.label-filter", Bindable.listOf(String.class)).orElse(List.of()));
        }
    }
}
