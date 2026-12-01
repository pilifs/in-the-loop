import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.util.DefaultLocale;
import org.junit.platform.launcher.*;
import org.junit.platform.launcher.core.*;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import java.util.*;

public class PublicCaller {
    static String inside; static boolean fail;
    static String locales(){return Locale.getDefault().toLanguageTag()+","+Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag()+","+Locale.getDefault(Locale.Category.FORMAT).toLanguageTag();}
    public static class Fixture{@Test @DefaultLocale("de-DE") public void sample(){inside=locales();if(fail)throw new AssertionError("intentional");}}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Locale original=Locale.getDefault(), display=Locale.getDefault(Locale.Category.DISPLAY), format=Locale.getDefault(Locale.Category.FORMAT);
        try{
            if(q==2)Locale.setDefault(Locale.Category.DISPLAY,Locale.FRANCE);
            Locale.setDefault(Locale.US);
            if(q!=2 && q!=3)Locale.setDefault(Locale.Category.DISPLAY,Locale.FRANCE);
            if(q!=3)Locale.setDefault(Locale.Category.FORMAT,Locale.JAPAN);
            fail=q==4;inside="unvisited";
            var request=LauncherDiscoveryRequestBuilder.request().selectors(DiscoverySelectors.selectMethod(Fixture.class,"sample"))
                .configurationParameter("junit.jupiter.execution.parallel.enabled","false").build();
            SummaryGeneratingListener result=new SummaryGeneratingListener();LauncherFactory.create().execute(request,result);
            return inside+"|"+locales()+"|"+result.getSummary().getTestsFailedCount();
        }finally{Locale.setDefault(original);Locale.setDefault(Locale.Category.DISPLAY,display);Locale.setDefault(Locale.Category.FORMAT,format);}
    }
}
