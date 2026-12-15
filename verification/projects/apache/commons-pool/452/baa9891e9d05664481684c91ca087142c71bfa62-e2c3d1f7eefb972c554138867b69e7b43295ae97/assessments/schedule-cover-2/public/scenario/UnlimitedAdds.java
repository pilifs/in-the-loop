import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReferenceArray;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;
import org.apache.commons.pool2.impl.GenericObjectPoolConfig;

/**
 * T1.17 of Commons Pool #452, for the schedule explorer: the control of T1.12 with no idle limit. Two callers, one
 * addObject() each, on an empty GenericObjectPool with maxIdle=-1 (maxTotal=2, FIFO, nonblocking, no evictor, JMX
 * off).
 *
 * The property: both calls return, each created one object, both are idle, and the pool lends them in the order
 * they were created. observe() returns "created=N idle=N fifo=[...]": the factory's own creation count,
 * getNumIdle(), and the names of exactly that many borrowObject() results in the order the pool lends them. A name
 * is the object's place in the factory's creation record (first, second, ...), found by reference.
 *
 * The factory succeeds and its creation record is one atomic counter and one atomic array: it orders two creations
 * by the counter and waits for nothing.
 *
 * setup() first runs the call twice and the readback on a throwaway pool of the same configuration with a factory
 * of its own, so that class loading and linkage are over before the callers start. The pool under study is
 * constructed after that and nothing is called on it before the callers.
 */
public final class UnlimitedAdds {
    static final int MAX_IDLE = -1;
    static final String[] ORDINALS = {"first", "second", "third", "fourth"};

    /** A pooled value with identity only. */
    static final class Token { }

    static final class Recorder extends BasePooledObjectFactory<Token> {
        final AtomicInteger made = new AtomicInteger();
        final AtomicReferenceArray<Token> inOrder = new AtomicReferenceArray<>(ORDINALS.length);

        @Override public Token create() {
            Token token = new Token();
            int place = made.getAndIncrement();
            if (place < ORDINALS.length) {
                inOrder.set(place, token);
            }
            return token;
        }

        @Override public PooledObject<Token> wrap(Token token) {
            return new DefaultPooledObject<>(token);
        }

        int creations() {
            return made.get();
        }

        String nameOf(Token token) {
            for (int place = 0; token != null && place < ORDINALS.length; place++) {
                if (inOrder.get(place) == token) {
                    return ORDINALS[place];
                }
            }
            return token == null ? "null" : "unknown";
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
