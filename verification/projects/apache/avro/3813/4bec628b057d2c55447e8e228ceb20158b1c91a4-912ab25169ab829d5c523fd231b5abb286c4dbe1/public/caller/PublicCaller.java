import org.apache.avro.*;
import org.apache.avro.data.TimeConversions.TimestampNanosConversion;
import java.time.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        TimestampNanosConversion converter = new TimestampNanosConversion();
        Schema schema = converter.getRecommendedSchema();
        LogicalType type = LogicalTypes.timestampNanos();
        Instant instant = q == 2 ? Instant.EPOCH.plusNanos(1) : q == 3
                ? Instant.ofEpochSecond(-1) : Instant.EPOCH.minusNanos(1);
        long number = converter.toLong(instant, schema, type);
        if (q != 4) return String.valueOf(number);
        Instant decoded = converter.fromLong(number, schema, type);
        return number + "|" + decoded.getEpochSecond() + "|" + decoded.getNano();
    }
}
