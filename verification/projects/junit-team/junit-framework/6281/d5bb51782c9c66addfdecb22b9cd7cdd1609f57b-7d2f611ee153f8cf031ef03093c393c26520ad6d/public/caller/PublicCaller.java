import org.junit.jupiter.api.*;
import org.junit.jupiter.api.extension.*;
import org.junit.platform.engine.CancellationToken;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.core.*;
import java.util.*;

public class PublicCaller {
    static CancellationToken token;static int mode;static final List<String> events=new ArrayList<>();
    public static class A implements BeforeEachCallback{public void beforeEach(ExtensionContext ctx){events.add("A-in");if(mode<=2 || mode==5)token.cancel();events.add("A-out");}}
    public static class B implements BeforeEachCallback{public void beforeEach(ExtensionContext ctx){events.add("B");}}
    public static class Base{
        @Test public void sample(){if(mode==4){events.add("T-in");token.cancel();events.add("T-out");}else events.add("test");}
        @AfterEach public void after(){events.add("after");}
    }
    public static class AWithAfter extends A implements AfterEachCallback {
        public void afterEach(ExtensionContext ctx){events.add("after-callback");}
    }
    @ExtendWith({AWithAfter.class,B.class}) public static class WithCallback extends Base{}
    @ExtendWith({A.class,B.class}) public static class AB extends Base{}
    @ExtendWith({B.class,A.class}) public static class BA extends Base{}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        events.clear();token=CancellationToken.create();mode=q;
        var discovery=LauncherDiscoveryRequestBuilder.request().selectors(DiscoverySelectors.selectClass(q==5?WithCallback.class:q==2?BA.class:AB.class))
            .configurationParameter("junit.jupiter.execution.parallel.enabled","false").build();
        LauncherFactory.create().execute(LauncherExecutionRequestBuilder.request(discovery).cancellationToken(token).build());
        return events.toString();
    }
}
