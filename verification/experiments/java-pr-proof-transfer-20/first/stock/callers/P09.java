import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;

public final class P09 {
    private static final class Derived {
        final ThreadPoolBulkheadConfig base;
        final ThreadPoolBulkheadConfig derived;

        Derived(int size) {
            base = ThreadPoolBulkheadConfig.custom()
                    .coreThreadPoolSize(1).maxThreadPoolSize(1).queueCapacity(1).build();
            derived = ThreadPoolBulkheadConfig.from(base).queueCapacity(size).build();
        }
    }

    public static void property(boolean larger) {
        int size = larger ? 5 : 2;
        Derived result = new Derived(size);
        assert result.base != result.derived && result.base.getQueueCapacity() == 1
                && result.derived.getQueueCapacity() == size : "P09 retain base and update copy";
    }

    public static void falseControl(boolean larger) {
        Derived result = new Derived(larger ? 5 : 2);
        assert result.derived.getQueueCapacity() == 8 : "P09 false after changing queue capacity";
    }

    public static void main(String[] args) {
        if (args.length != 0) {
            if (args.length != 2 || !("true".equals(args[1]) || "false".equals(args[1]))) {
                throw new IllegalArgumentException("Expected property or falseControl and a Boolean");
            }
            boolean input = Boolean.parseBoolean(args[1]);
            if ("property".equals(args[0])) {
                property(input);
            } else if ("falseControl".equals(args[0])) {
                falseControl(input);
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        ThreadPoolBulkheadConfig fresh = ThreadPoolBulkheadConfig.custom()
                .coreThreadPoolSize(1).maxThreadPoolSize(1).queueCapacity(8).build();
        for (int size : new int[] {2, 5}) {
            Derived result = new Derived(size);
            System.out.println("requested=" + size + " base=" + result.base.getQueueCapacity()
                    + " derived=" + result.derived.getQueueCapacity() + " identical=" + (result.base == result.derived)
                    + " untouched_cores=" + result.base.getCoreThreadPoolSize() + "/" + result.derived.getCoreThreadPoolSize());
        }
        System.out.println("independent_queue_control=" + fresh.getQueueCapacity());
    }
}
