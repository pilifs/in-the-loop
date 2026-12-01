import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.aggregator.ArgumentsAccessor;
import org.junit.platform.launcher.*;
import org.junit.platform.launcher.core.*;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import java.util.*;

public class PublicCaller {
    static final List<List<String>> rows=new ArrayList<>();
    static void read(ArgumentsAccessor a){List<String> row=new ArrayList<>();for(int i=0;i<a.size();i++)row.add(a.getString(i));rows.add(row);}
    public static class Fixture{
        @ParameterizedTest @CsvSource({"a, 'b","c', d"}) public void r1(ArgumentsAccessor a){read(a);}
        @ParameterizedTest @CsvSource({"c', d","a, 'b"}) public void r2(ArgumentsAccessor a){read(a);}
        @ParameterizedTest @CsvSource({"a, 'b'","c, d"}) public void r3(ArgumentsAccessor a){read(a);}
        @ParameterizedTest @CsvSource({"a, 'b\nc', d"}) public void r4(ArgumentsAccessor a){read(a);}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        rows.clear();
        LauncherDiscoveryRequest request=LauncherDiscoveryRequestBuilder.request()
            .selectors(DiscoverySelectors.selectMethod(Fixture.class,"r"+q,"org.junit.jupiter.params.aggregator.ArgumentsAccessor"))
            .configurationParameter("junit.jupiter.execution.parallel.enabled","false").build();
        SummaryGeneratingListener result=new SummaryGeneratingListener();
        LauncherFactory.create().execute(request,result);
        return result.getSummary().getTestsSucceededCount()+"/"+result.getSummary().getTestsFailedCount()+"|"+rows;
    }
}
