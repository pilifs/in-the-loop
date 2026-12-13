import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.apache.avro.Schema;
import org.apache.avro.SchemaNormalization;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.MappingIterator;
import tools.jackson.databind.ObjectReader;
import tools.jackson.dataformat.avro.AvroMapper;
import tools.jackson.dataformat.avro.AvroReadFeature;
import tools.jackson.dataformat.avro.AvroSchema;

public class PublicCaller {
    private static final Path DATA = Path.of("fixtures");

    private static Schema schema(String name) throws Exception {
        return new Schema.Parser().parse(Files.readString(DATA.resolve(name + ".avsc")));
    }

    public static String observe(String[] args) throws Exception {
        AvroMapper mapper = new AvroMapper();
        if (args[0].equals("raw")) {
            AvroSchema integer = new AvroSchema(Schema.create(Schema.Type.INT));
            return mapper.reader(integer).forType(Integer.class)
                    .readValue(Files.readAllBytes(DATA.resolve("unframed.avro"))).toString();
        }
        Schema writer = schema("writer");
        long fingerprint = SchemaNormalization.parsingFingerprint64(writer);
        byte[] wire = Files.readAllBytes(DATA.resolve(args[1] + ".avro"));
        if (wire.length != (args[1].equals("concatenated") ? 22 : 11)) throw new AssertionError();
        for (int offset = 0; offset < wire.length; offset += 11) {
            ByteBuffer frame = ByteBuffer.wrap(wire, offset, 11).order(ByteOrder.LITTLE_ENDIAN);
            if (frame.get() != (byte) 0xc3 || frame.get() != 1 || frame.getLong() != fingerprint)
                throw new AssertionError("producer fingerprint");
        }
        AvroSchema resolving = new AvroSchema(writer).withReaderSchema(new AvroSchema(schema("reader")));
        ObjectReader reader = mapper.reader(resolving).forType(JsonNode.class);
        if (args[0].equals("opt")) {
            String name = "READ_SINGLE_OBJECT_ENCODING";
            if (Arrays.stream(AvroReadFeature.values()).noneMatch(f -> f.name().equals(name)))
                return "feature absent";
            reader = reader.with(AvroReadFeature.valueOf(name));
        }
        List<Integer> values = new ArrayList<>();
        String stop = "EOF";
        try (MappingIterator<JsonNode> it = reader.readValues(wire)) {
            while (it.hasNextValue()) {
                if (values.size() >= wire.length) throw new AssertionError("decoder made no progress");
                values.add(it.nextValue().get("reading").intValue());
            }
        } catch (RuntimeException ex) {
            stop = ex.getClass().getName() + " " + ex.getMessage();
        }
        return Long.toHexString(fingerprint) + " " + values.size() + " " + values + " " + stop;
    }
}
