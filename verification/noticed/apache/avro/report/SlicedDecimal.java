import java.math.BigDecimal;
import java.nio.ByteBuffer;
import org.apache.avro.Conversions;
import org.apache.avro.LogicalType;
import org.apache.avro.LogicalTypes;
import org.apache.avro.Schema;

public class SlicedDecimal {
    public static void main(String[] args) {
        Conversions.BigDecimalConversion conversion = new Conversions.BigDecimalConversion();
        LogicalType type = LogicalTypes.bigDecimal();
        Schema schema = type.addToSchema(Schema.create(Schema.Type.BYTES));
        ByteBuffer seven = conversion.toBytes(new BigDecimal("7"), schema, type);
        ByteBuffer price = conversion.toBytes(new BigDecimal("12.30"), schema, type);
        ByteBuffer both = ByteBuffer.allocate(seven.remaining() + price.remaining());
        both.put(seven).put(price.duplicate()).position(both.capacity() - price.remaining());

        System.out.println("12.30 by itself: " + conversion.fromBytes(price, schema, type));
        System.out.println("12.30 behind a 7: " + conversion.fromBytes(both.slice(), schema, type));
        try {
            System.out.println("12.30 read-only: " + conversion.fromBytes(price.asReadOnlyBuffer(), schema, type));
        } catch (RuntimeException e) {
            System.out.println("12.30 read-only: " + e);
        }
    }
}
