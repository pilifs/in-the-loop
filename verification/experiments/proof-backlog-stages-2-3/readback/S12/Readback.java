import java.time.Duration;
import java.time.temporal.ChronoUnit;
import org.springframework.boot.convert.DurationStyle;

class Readback {
    static String inspect(String name,long[] v) {
        long m=v.length==1?-1:v[0];
        String phase="construction";
        String text="";
        try {
            Duration d=Duration.of(m,ChronoUnit.MICROS).plusNanos(v[v.length-1]);
            phase="print";
            text=DurationStyle.SIMPLE.print(d,ChronoUnit.MICROS);
            phase="parse";
            return "text="+text+" parsed="+DurationStyle.SIMPLE.parse(text);
        } catch (RuntimeException e) { return phase+" threw "+e.getClass().getName()+" text="+text+" cause="+e.getCause(); }
    }
}
