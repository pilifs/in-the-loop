import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSException;
import jakarta.jms.Session;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.jms.connection.SingleConnectionFactory;

public class ClosedConnection {
    static final AtomicInteger made = new AtomicInteger();

    /** A broker that takes every connection but the second one. */
    static Connection connect() throws JMSException {
        int number = made.incrementAndGet();
        if (number == 2) {
            throw new JMSException("the broker is away");
        }
        boolean[] closed = {false};
        return (Connection) Proxy.newProxyInstance(Connection.class.getClassLoader(), new Class<?>[] {Connection.class}, (proxy, method, arguments) -> {
            if (method.getName().equals("close")) {
                closed[0] = true;
            } else if (method.getName().equals("createSession")) {
                if (closed[0]) {
                    throw new JMSException("connection " + number + " is closed");
                }
                return Proxy.newProxyInstance(Session.class.getClassLoader(), new Class<?>[] {Session.class}, (session, called, given) -> null);
            }
            return method.getName().equals("toString") ? "connection " + number : null;
        });
    }

    public static void main(String[] args) throws JMSException {
        ConnectionFactory broker = (ConnectionFactory) Proxy.newProxyInstance(ConnectionFactory.class.getClassLoader(), new Class<?>[] {ConnectionFactory.class},
                (proxy, method, arguments) -> method.getName().equals("createConnection") ? connect() : null);
        var factory = new SingleConnectionFactory(broker);
        factory.createConnection().createSession();
        try {
            factory.initConnection();
        } catch (JMSException e) {
            System.out.println("initConnection: " + e.getMessage());
        }
        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                factory.createConnection().createSession();
                System.out.println("attempt " + attempt + ": a new session");
            } catch (JMSException e) {
                System.out.println("attempt " + attempt + " after the broker is back: " + e.getMessage());
            }
        }
    }
}
