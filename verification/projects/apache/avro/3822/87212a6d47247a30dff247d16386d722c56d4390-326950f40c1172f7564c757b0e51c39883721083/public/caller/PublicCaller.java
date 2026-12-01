import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.apache.avro.Schema;
import org.apache.avro.idl.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> symbols=q==2?List.of("INACTIVE","ACTIVE"):List.of("ACTIVE","INACTIVE");
        Schema schema=q==3?Schema.createEnum("Status",null,"naming",symbols):Schema.createEnum("Status",null,"naming",symbols,"ACTIVE");
        StringWriter text=new StringWriter();
        if(q==4)IdlUtils.writeIdlSchema(text,schema);else IdlUtils.writeIdlProtocol(text,schema);
        String source=text.toString();
        IdlFile parsed=new IdlReader().parse(new ByteArrayInputStream(source.getBytes(StandardCharsets.UTF_8)));
        Schema found=q==4?parsed.getMainSchema():parsed.getNamedSchemas().get("naming.Status");
        return found.getEnumSymbols()+"|"+found.getEnumDefault()+"|"+java.util.regex.Pattern.compile("}\\s*=\\s*ACTIVE\\s*;").matcher(source).find();
    }
}
