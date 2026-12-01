import ch.qos.logback.core.ContextBase;
import ch.qos.logback.core.rolling.helper.FileNamePattern;
import java.time.Instant;
import java.util.regex.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Instant time = Instant.parse("2003-05-20T12:00:00Z");
        String pattern = q<=2?"app.(%i).log":q==3?"app-%i-log":q==4?"dir(x/foo+[%d{yyyy.MM.dd,UTC}].(%i).txt":"r-%d{yyyy+MM,UTC}-%i";
        FileNamePattern p=new FileNamePattern(pattern,new ContextBase());
        String text=q==1?"app.(7).log":q==2?"app.7.log":q==3?"app-7-log":p.convertMultipleArguments(time,7);
        try {
            Matcher m=Pattern.compile(p.toRegexForFixedDate(time)).matcher(text);
            String fixed=m.matches()?m.groupCount()+","+m.group(1):"miss";
            return q<=3?fixed:text+"|"+Pattern.matches(p.toRegex(),text)+"|"+fixed;
        } catch(PatternSyntaxException ex){return "PatternSyntaxException";}
    }
}
