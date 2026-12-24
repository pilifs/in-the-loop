import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.ImportAutoConfiguration;
import org.springframework.boot.autoconfigure.task.TaskExecutionAutoConfiguration;
import org.springframework.boot.builder.SpringApplicationBuilder;

@ImportAutoConfiguration(TaskExecutionAutoConfiguration.class)
public class KeepAlive {
    public static void main(String[] args) {
        for (String keepAlive : new String[] {"1s", "500ms"}) {
            try (var context = new SpringApplicationBuilder(KeepAlive.class).web(WebApplicationType.NONE).logStartupInfo(false)
                    .properties("spring.main.banner-mode=off").run("--spring.task.execution.pool.keep-alive=" + keepAlive)) {
                context.getBean("applicationTaskExecutor");
                System.out.println(keepAlive + ": the executor is there");
            } catch (RuntimeException e) {
                Throwable cause = e;
                while (cause.getCause() != null) {
                    cause = cause.getCause();
                }
                System.out.println(keepAlive + ": " + cause);
            }
        }
    }
}
