import java.util.*;
import java.util.regex.*;
import org.apache.logging.log4j.core.impl.*;
import org.apache.logging.log4j.core.layout.Rfc5424Layout;
import org.apache.logging.log4j.message.*;
import org.apache.logging.log4j.util.StringMap;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        var layout=Rfc5424Layout.newBuilder();
        if(q==5)layout.setMdcPrefix("ctx.").setEventPrefix("evt.");
        var event=Log4jLogEvent.newBuilder();
        String id=q==4?"Transfer@32473":q==5?"mdc":"Transfer";
        StructuredDataMessage a=new StructuredDataMessage(id,"body","Audit"), b=new StructuredDataMessage(id,"body","Audit");
        if(q==5) {
            a.put("Amount","1"); StringMap ctx=ContextDataFactory.createContextData();ctx.putValue("login","joe");
            event.setContextData(ctx).setMessage(a);
        } else {
            a.put("Key","one");a.put("A","x"); b.put("Key","two");b.put("B","y");
            event.setMessage(new StructuredDataCollectionMessage(q==3?List.of(a):q==2?List.of(b,a):List.of(a,b)));
        }
        var beforeA=new TreeMap<>(a.getData());var beforeB=new TreeMap<>(b.getData());
        String result;
        try {
            String output=layout.build().toSerializable(event.build());
            Matcher match=Pattern.compile(q==5?"\\[mdc[^ ]* ([^\\]]*)\\]":"\\[Transfer@32473[^\\]]*\\]").matcher(output);
            List<String> elements=new ArrayList<>();
            while(match.find())elements.add(q==5?match.group(1):match.group());
            result=String.join("|",elements);
        } catch(NullPointerException | UnsupportedOperationException failure){result=failure.getClass().getSimpleName();}
        return result+(q==4?"|"+(beforeA.equals(a.getData())&&beforeB.equals(b.getData())):"");
    }
}
