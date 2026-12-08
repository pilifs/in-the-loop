import java.util.NoSuchElementException;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;
import org.apache.commons.pool2.impl.GenericObjectPoolConfig;

/**
 * T1.12 of Commons Pool #452, for the schedule explorer: two callers, one addObject() each, on an empty
 * GenericObjectPool with one idle place (maxIdle=1, maxTotal=2, FIFO, nonblocking, no evictor, JMX off).
 *
 * The property: after both calls have returned the pool holds exactly one idle object, the one its creating caller
 * made. observe() returns "created=N idle=N fifo=[...]": the factory's own creation count, getNumIdle(), and the
 * names of exactly that many borrowObject() results in the order the pool lends them, each compared by reference
 * with the object the factory made for caller A or caller B.
 *
 * The factory succeeds and coordinates nothing: a creation is recorded in fields that only the creating caller's
 * thread writes, so the factory adds no order between the two callers. A caller is known by the name the explorer's
 * launcher gives its thread ("itl-actor-0" is A, "itl-actor-1" is B); a creation on any other thread is counted
 * apart and its object has no name, so a launcher that named threads otherwise could not yield an allowed string.
 *
 * setup() first runs both paths of the call (an add that creates, an add that finds the place taken) and the
 * readback on a throwaway pool with a factory of its own, so that class loading and linkage are over before the
 * callers start. The pool under study is constructed after that and nothing is called on it before the callers.
 */
public final class OnePlaceAdds {
    static final int MAX_IDLE = 1;

    /** A pooled value with identity only. */
    static final class Token { }

    static final class Recorder extends BasePooledObjectFactory<Token> {
        volatile Token byA, byB;
        volatile int madeByA, madeByB, madeElsewhere;

        @Override public Token create() {
            Token token = new Token();
            String thread = Thread.currentThread().getName();
            char last = thread.charAt(thread.length() - 1);
            if (thread.startsWith("itl-actor-") && last == '0') {
                madeByA++;
                byA = token;
            } else if (thread.startsWith("itl-actor-") && last == '1') {
                madeByB++;
                byB = token;
            } else {
                madeElsewhere++;
            }
            return token;
        }

        @Override public PooledObject<Token> wrap(Token token) {
            return new DefaultPooledObject<>(token);
        }

        int creations() {
            return madeByA + madeByB + madeElsewhere;
        }

        String nameOf(Token token) {
            return token == null ? "null" : token == byA ? "A" : token == byB ? "B" : "unknown";
        }
    }

    static GenericObjectPool<Token> pool;
    static Recorder factory;
    static volatile boolean returnedA, returnedB;

    static GenericObjectPool<Token> newPool(Recorder recorder) {
        GenericObjectPoolConfig<Token> config = new GenericObjectPoolConfig<>();
        config.setMaxTotal(2);
        config.setMaxIdle(MAX_IDLE);
        config.setMinIdle(0);
        config.setLifo(false);
        config.setBlockWhenExhausted(false);
        config.setJmxEnabled(false);
        return new GenericObjectPool<>(recorder, config);
    }

    static void setup() throws Exception {
        Recorder warmFactory = new Recorder();
        GenericObjectPool<Token> warm = newPool(warmFactory);
        warm.addObject();
        warm.addObject();
        readback(warm, warmFactory);
        factory = new Recorder();
        pool = newPool(factory);
    }

    static void actor0() throws Exception {
        pool.addObject();
        returnedA = true;
    }

    static void actor1() throws Exception {
        pool.addObject();
        returnedB = true;
    }

    /** The terminal observation. It calls nothing on the pool unless both callers have returned normally. */
    static String observe() {
        if (!returnedA || !returnedB) {
            return "unfinished returned=[" + (returnedA ? "A" : "") + (returnedA && returnedB ? "," : "") + (returnedB ? "B" : "") + "]";
        }
        return readback(pool, factory);
    }

    static String readback(GenericObjectPool<Token> from, Recorder recorder) {
        int created = recorder.creations();
        int idle = from.getNumIdle();
        StringBuilder fifo = new StringBuilder();
        for (int i = 0; i < idle; i++) {
            String name;
            try {
                name = recorder.nameOf(from.borrowObject());
            } catch (NoSuchElementException exhausted) {
                name = "none";
            } catch (Exception thrown) {
                name = "threw:" + thrown.getClass().getName();
            }
            fifo.append(i == 0 ? "" : ",").append(name);
        }
        String seen = "created=" + created + " idle=" + idle + " fifo=[" + fifo + "]";
        int after = recorder.creations();
        return after == created ? seen : seen + " created-while-draining=" + (after - created);
    }
}
