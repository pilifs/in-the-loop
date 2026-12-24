import ch.qos.logback.core.rolling.helper.RollingCalendar;

public class WeeklyNames {
    public static void main(String[] args) {
        for (String pattern : new String[] {"EEE", "EEE-a", "dd", "dd-a"}) {
            System.out.println("%d{" + pattern + "}: " + (new RollingCalendar(pattern).isCollisionFree() ? "accepted" : "refused"));
        }
    }
}
