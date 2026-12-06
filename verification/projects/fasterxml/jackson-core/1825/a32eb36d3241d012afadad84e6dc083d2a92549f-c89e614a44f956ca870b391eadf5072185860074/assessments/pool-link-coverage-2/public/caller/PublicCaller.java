import java.util.ArrayList;
import java.util.List;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

public final class PublicCaller {
    private record Entry(Pool receiver, BufferRecycler argument, Boolean linked, int call) {}

    private static final class Pool implements RecyclerPool<BufferRecycler> {
        final Trial trial;

        Pool(Trial trial) {
            this.trial = trial;
        }

        @Override public BufferRecycler acquirePooled() {
            throw new AssertionError("unexpected acquirePooled");
        }

        @Override public void releasePooled(BufferRecycler x) {
            trial.entries.add(new Entry(this, x, x == null ? null : x.isLinkedWithPool(), trial.call));
        }
    }

    private static final class Trial {
        final BufferRecycler r = new BufferRecycler();
        BufferRecycler s;
        final Pool a = new Pool(this);
        final Pool b = new Pool(this);
        final List<Entry> entries = new ArrayList<>();
        int call;

        String sample() {
            return r.isLinkedWithPool() + ":" + entries.size();
        }

        long count(Pool pool) {
            return entries.stream().filter(entry -> entry.receiver() == pool).count();
        }

        String log(boolean positions) {
            List<String> trace = new ArrayList<>();
            for (Entry entry : entries) {
                String pool = entry.receiver() == a ? "A" : entry.receiver() == b ? "B" : "other";
                BufferRecycler x = entry.argument();
                String argument = x == null ? "null" : x == r ? "r" : x == s ? "s" : "other";
                trace.add(pool + "(" + argument + "," + entry.linked() + ")" + (positions ? "@" + entry.call() : ""));
            }
            return trace.isEmpty() ? "[]" : String.join(",", trace);
        }

        String serial(int linkPosition) {
            List<String> samples = new ArrayList<>();
            BufferRecycler returned = null;
            for (call = 1; call <= 3; call++) {
                if (call == linkPosition) {
                    returned = r.withPool(a);
                } else {
                    r.releaseToPool();
                }
                samples.add(sample());
            }
            return (returned == r ? "r" : "different") + "|" + String.join(",", samples)
                    + "|" + log(true) + "|normal";
        }

        String emptyRelease() {
            String before = sample();
            r.releaseToPool();
            return before + "," + sample() + "|" + log(false) + "|normal";
        }

        String duplicate(boolean nullArgument) {
            r.withPool(a);
            String exception = "normal";
            String handler = "no-handler";
            try {
                try {
                    r.withPool(nullArgument ? null : b);
                } catch (IllegalStateException duplicate) {
                    exception = exceptionName(duplicate);
                    handler = "duplicate-handler";
                }
            } catch (Throwable other) {
                exception = exceptionName(other);
                handler = "outer-handler";
            }
            String atCatch = sample();
            String release = "normal-release";
            try {
                r.releaseToPool();
            } catch (Throwable other) {
                release = exceptionName(other);
            }
            return exception + (nullArgument ? "|" + handler : "") + "|" + atCatch + "," + sample()
                    + "|" + log(false) + "|" + release;
        }

        String separateStorage() {
            r.withPool(a);
            byte[] marker = r.allocByteBuffer(BufferRecycler.BYTE_READ_IO_BUFFER);
            r.releaseByteBuffer(0, marker);
            s = new BufferRecycler();
            s.withPool(b);
            if (!entries.isEmpty()) return "early delivery|" + log(false);

            r.releaseToPool();
            String first = r.isLinkedWithPool() + "," + s.isLinkedWithPool() + "," + count(a) + "," + count(b);
            String markerRead = r.allocByteBuffer(0) == marker ? "same-marker" : "different-marker";
            int afterFirst = entries.size();
            r.releaseToPool();
            if (entries.size() != afterFirst) return "delivery during final r release|" + log(false);
            s.releaseToPool();
            String end = r.isLinkedWithPool() + "," + s.isLinkedWithPool() + "," + count(a) + "," + count(b);
            return "after-first=" + first + "," + markerRead + "|" + log(false) + "|end=" + end + "|normal";
        }
    }

    private static String exceptionName(Throwable t) {
        if (t.getClass() == IllegalStateException.class) return "IllegalStateException";
        if (t.getClass() == NullPointerException.class) return "NullPointerException";
        return t.getClass().getName();
    }

    public static String observe(String[] args) {
        Trial trial = new Trial();
        return switch (args[0]) {
            case "q1" -> trial.serial(1);
            case "q2" -> trial.serial(2);
            case "q3" -> trial.emptyRelease();
            case "q4" -> trial.duplicate(false);
            case "q5" -> trial.separateStorage();
            case "q6" -> trial.duplicate(true);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
