import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.*;
import java.util.Arrays;
import org.apache.avro.Schema;
import org.apache.avro.SchemaNormalization;
import org.apache.avro.generic.*;
import org.apache.avro.io.*;
import org.apache.avro.message.*;

public class Produce {
    private static byte[] bytes(ByteBuffer buffer) {
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }

    public static void main(String[] args) throws Exception {
        Path out = Path.of(args[0]);
        String writerText = "{\"type\":\"record\",\"name\":\"Meter\",\"fields\":[{\"name\":\"count\",\"type\":\"int\"}]}";
        String readerText = "{\"type\":\"record\",\"name\":\"Meter\",\"fields\":[{\"name\":\"reading\",\"aliases\":[\"count\"],\"type\":\"int\"}]}";
        Schema writer = new Schema.Parser().parse(writerText);
        Schema reader = new Schema.Parser().parse(readerText);
        long fp = SchemaNormalization.parsingFingerprint64(writer);
        BinaryMessageEncoder<GenericRecord> encoder = new BinaryMessageEncoder<>(GenericData.get(), writer);
        BinaryMessageDecoder<GenericRecord> decoder = new BinaryMessageDecoder<>(GenericData.get(), reader);
        decoder.addSchema(writer);
        ByteArrayOutputStream joined = new ByteArrayOutputStream();
        for (int value : new int[]{7, 42}) {
            GenericRecord record = new GenericData.Record(writer);
            record.put("count", value);
            byte[] wire = bytes(encoder.encode(record));
            if (wire[0] != (byte) 0xc3 || wire[1] != 1 || ByteBuffer.wrap(wire, 2, 8).order(ByteOrder.LITTLE_ENDIAN).getLong() != fp)
                throw new AssertionError("unexpected writer fingerprint or header");
            GenericRecord roundTrip = decoder.decode(ByteBuffer.wrap(wire));
            if (!Integer.valueOf(value).equals(roundTrip.get("reading"))) throw new AssertionError("aliased readback");
            Files.write(out.resolve("record-" + value + ".avro"), wire);
            joined.write(wire);
        }
        ByteArrayOutputStream raw = new ByteArrayOutputStream();
        BinaryEncoder plain = EncoderFactory.get().binaryEncoder(raw, null);
        plain.writeInt(-98);
        plain.flush();
        if (!Arrays.equals(raw.toByteArray(), new byte[]{(byte)0xc3, 1}) || DecoderFactory.get().binaryDecoder(raw.toByteArray(), null).readInt() != -98)
            throw new AssertionError("unframed int control");
        Files.write(out.resolve("unframed.avro"), raw.toByteArray());
        Files.write(out.resolve("concatenated.avro"), joined.toByteArray());
        Files.writeString(out.resolve("writer.avsc"), writerText);
        Files.writeString(out.resolve("reader.avsc"), readerText);
        System.out.printf("%016x%n", fp);
    }
}
