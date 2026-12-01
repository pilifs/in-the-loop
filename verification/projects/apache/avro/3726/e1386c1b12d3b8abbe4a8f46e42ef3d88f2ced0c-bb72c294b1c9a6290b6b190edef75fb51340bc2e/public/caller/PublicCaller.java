import java.io.*;
import java.util.*;
import org.apache.avro.*;
import org.apache.avro.generic.*;
import org.apache.avro.file.*;

public class PublicCaller {
    static final ThreadLocal<String> override=new ThreadLocal<>();
    static class View extends DataFileStream<Integer> {
        View(InputStream source) throws IOException { super(source,new GenericDatumReader<>()); }
        public String getMetaString(String key) {
            return DataFileConstants.SCHEMA.equals(key) ? override.get() : super.getMetaString(key);
        }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        try(DataFileWriter<Integer> writer=new DataFileWriter<>(new GenericDatumWriter<>())) {
            writer.create(Schema.create(Schema.Type.INT),bytes); writer.append(4); writer.append(9);
        }
        String duplicate="{\"type\":\"enum\",\"name\":\"E\",\"symbols\":[\"X\",\"X\"]}";
        override.set(q==1?duplicate:q>=4?null:"\"int\"");
        ByteArrayInputStream stream=new ByteArrayInputStream(bytes.toByteArray());
        try(DataFileStream<Integer> reader=q==3 ? new DataFileStream<>(stream,new GenericDatumReader<>()) : new View(stream)) {
            List<Integer> records=new ArrayList<>();
            while(reader.hasNext()) records.add(reader.next());
            return reader.getSchema().getType().name()+"|"+records+"|"+reader.hasNext();
        } catch(Exception e) {
            if(q==5)return e instanceof IOException ? "checked|"+e.getMessage()+"|"+(e.getCause()==null) : (e instanceof RuntimeException?"unchecked":e.getClass().getName());
            String detail=e instanceof IOException ? "|"+e.getMessage()+"|"+(e.getCause()==null?"null":e.getCause().getClass().getSimpleName()) : "";
            return e.getClass().getSimpleName()+detail;
        } finally { override.remove(); }
    }
}
