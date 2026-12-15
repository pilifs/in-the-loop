import java.time.Duration;
import java.time.temporal.ChronoUnit;
import org.springframework.boot.convert.DurationStyle;

public class Edges {
    public static void main(String[] args) {
        long[] values = {Long.MIN_VALUE,Long.MIN_VALUE+1,-1,0,1,Long.MAX_VALUE-1,Long.MAX_VALUE};
        for (long m : values) for (int r : new int[]{-1000,-999,-1,0,1,999,1000}) {
            String phase = "construct";
            String text = "-";
            try {
                Duration d = Duration.of(m,ChronoUnit.MICROS).plusNanos(r);
                phase = "print";
                text = DurationStyle.SIMPLE.print(d,ChronoUnit.MICROS);
                phase = "parse";
                Duration back = DurationStyle.SIMPLE.parse(text);
                System.out.println(m+" "+r+" "+text+" ok "+back.getSeconds()+" "+back.getNano());
            } catch (Exception e) {
                System.out.println(m+" "+r+" "+text+" "+phase+" "+e.getClass().getName()+" "+e.getCause());
            }
        }
    }
}
