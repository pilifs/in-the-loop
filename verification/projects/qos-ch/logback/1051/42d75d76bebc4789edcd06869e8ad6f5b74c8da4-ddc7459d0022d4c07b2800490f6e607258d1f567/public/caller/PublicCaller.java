import ch.qos.logback.core.rolling.helper.RollingCalendar;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ZoneId zone=ZoneId.of(q==5?"America/New_York":"UTC");
        String pattern=q==3?"yyyy-MM-dd":q==7?"EEE-a":"yyyy-MM-dd-a";
        RollingCalendar cal=new RollingCalendar(pattern,TimeZone.getTimeZone(zone),Locale.US);
        Instant start=Instant.parse(q==2?"2026-01-02T12:00:00Z":q==5?"2026-03-08T05:00:00Z":q>=4?"2026-01-02T00:00:00Z":"2026-01-02T11:59:59Z");
        if(q==4){
            Instant stop=Instant.parse("2026-01-03T12:00:00Z"), cursor=start; List<String> dates=new ArrayList<>();
            for(int i=0;i<5;i++){Instant next=cal.getNextTriggeringDate(cursor);if(next.isAfter(stop))break;dates.add(next.toString());cursor=next;}
            return cal.periodBarriersCrossed(start.toEpochMilli(),stop.toEpochMilli())+","+dates;
        }
        if(q==5)return cal.getNextTriggeringDate(start).toString();
        if(q==6){Instant end=cal.getEndOfNextNthPeriod(start,1073741824);return end.equals(start)?"same":end.isAfter(start)?"later":"earlier";}
        if(q==7){DateTimeFormatter f=DateTimeFormatter.ofPattern("EEE-a",Locale.US).withZone(zone);
            return cal.isCollisionFree()+","+f.format(Instant.parse("2026-01-05T09:00:00Z")).equals(f.format(Instant.parse("2026-01-12T09:00:00Z")));}
        return cal.getPeriodicityType()+","+cal.getNextTriggeringDate(start);
    }
}
