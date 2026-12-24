import java.io.IOException;
import java.util.NoSuchElementException;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;

public class LostSlot {
    public static void main(String[] args) throws Exception {
        GenericObjectPool<Object> pool = new GenericObjectPool<>(new BasePooledObjectFactory<Object>() {
            private boolean failed;

            @Override
            public Object create() {
                return new Object();
            }

            @Override
            public PooledObject<Object> wrap(Object object) {
                return new DefaultPooledObject<>(object);
            }

            @Override
            public void passivateObject(PooledObject<Object> object) throws IOException {
                if (!failed) {
                    failed = true;
                    throw new IOException("connection reset");
                }
            }
        });
        pool.setMaxTotal(1);
        pool.setBlockWhenExhausted(false);    // with the default, borrowObject() would wait for ever
        try {
            pool.addObject();
        } catch (IOException e) {
            System.out.println("addObject failed: " + e.getMessage());
        }
        System.out.println("active=" + pool.getNumActive() + " idle=" + pool.getNumIdle());
        try {
            pool.borrowObject();
            System.out.println("borrowed an object");
        } catch (NoSuchElementException e) {
            System.out.println("borrowObject failed: " + e.getMessage());
        }
    }
}
