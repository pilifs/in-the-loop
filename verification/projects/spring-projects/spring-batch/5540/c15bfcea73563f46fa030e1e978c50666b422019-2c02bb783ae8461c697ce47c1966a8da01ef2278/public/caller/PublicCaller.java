import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.springframework.batch.infrastructure.item.ExecutionContext;
import org.springframework.batch.infrastructure.item.database.JpaPagingItemReader;

public class PublicCaller {
    private final List<String> events = new ArrayList<>();
    private final IllegalStateException failure = new IllegalStateException("factory");
    private int attempts;

    private EntityManager manager(int id) {
        return (EntityManager) Proxy.newProxyInstance(getClass().getClassLoader(),
                new Class<?>[]{EntityManager.class}, (proxy, method, args) -> {
                    if (!method.getName().equals("close")) throw new AssertionError(method);
                    events.add("close(m" + id + ")");
                    return null;
                });
    }

    private EntityManagerFactory factory(int failAt) {
        return (EntityManagerFactory) Proxy.newProxyInstance(getClass().getClassLoader(),
                new Class<?>[]{EntityManagerFactory.class}, (proxy, method, args) -> {
                    if (!method.getName().equals("createEntityManager") || args.length != 1
                            || !(args[0] instanceof Map)) throw new AssertionError(method);
                    int id = ++attempts;
                    if (id == failAt) {
                        events.add("create#" + id + " threw e");
                        throw failure;
                    }
                    events.add("create(m" + id + ")");
                    return manager(id);
                });
    }

    private boolean phase(String phase, Runnable action) {
        try {
            action.run();
            events.add(phase + "=ok");
            return true;
        } catch (RuntimeException problem) {
            Throwable cause = problem.getCause();
            String detail = cause == failure ? "e" : cause == null ? "none" : cause.getClass().getName();
            events.add(phase + "=" + problem.getClass().getName() + ">" + detail);
            return false;
        }
    }

    private String run(String test) throws Exception {
        int failAt = switch (test) {
            case "failed", "retry" -> 1;
            case "reuse" -> 2;
            case "idle", "ordinary" -> 0;
            default -> throw new IllegalArgumentException(test);
        };
        JpaPagingItemReader<Object> reader = new JpaPagingItemReader<>(factory(failAt));
        reader.setQueryString("select o from Object o");
        reader.afterPropertiesSet();
        if (!test.equals("idle")) phase("open", () -> reader.open(new ExecutionContext()));
        phase("close", reader::close);
        if (test.equals("retry") || test.equals("reuse")) {
            boolean opened = phase("open2", () -> reader.open(new ExecutionContext()));
            if (opened || test.equals("reuse")) phase("close2", reader::close);
        }
        return events.toString();
    }

    public static String observe(String[] args) throws Exception {
        return new PublicCaller().run(args[0]);
    }
}
