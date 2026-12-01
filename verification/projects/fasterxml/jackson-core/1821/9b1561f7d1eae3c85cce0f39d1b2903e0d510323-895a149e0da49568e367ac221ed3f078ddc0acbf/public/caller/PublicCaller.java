import java.util.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import tools.jackson.core.*;
import tools.jackson.core.async.*;
import tools.jackson.core.json.*;

public class PublicCaller {
    static String drain(JsonParser p,byte[] input,ByteBufferFeeder feeder) {
        List<String> rows=new ArrayList<>(); int offset=0; boolean ended=false;
        for(int step=0;step<150;step++) {
            if(feeder!=null && !ended && feeder.needMoreInput()) {
                if(offset==input.length){feeder.endOfInput();ended=true;}
                else { feeder.feedInput(ByteBuffer.wrap(new byte[]{input[offset]})); offset++; }
            }
            JsonToken token=p.nextToken();
            if(token==null)return rows.toString();
            if(token.isNumeric()) {
                boolean flag=p.isNaN(); rows.add(token+":"+flag+":"+p.getDoubleValue());
            }
        }
        throw new IllegalStateException("tokenizer did not exhaust the finite document");
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonFactory factory=JsonFactory.builder().enable(JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS).build();
        byte[] bytes=(q==2?"[Infinity,1.5,NaN]":q==3?"[0,1.5]":"[NaN,1.5,Infinity]").getBytes(StandardCharsets.UTF_8);
        ObjectReadContext context=ObjectReadContext.empty();
        if(q==4) {
            String slow;
            try(JsonParser p=factory.createNonBlockingByteBufferParser(context)) {
                slow=drain(p,bytes,(ByteBufferFeeder)p.nonBlockingInputFeeder());
            }
            try(JsonParser p=factory.createParser(context,bytes)) { return slow+"|"+drain(p,bytes,null); }
        }
        try(JsonParser p=factory.createNonBlockingByteArrayParser(context)) {
            ByteArrayFeeder feeder=(ByteArrayFeeder)p.nonBlockingInputFeeder();
            feeder.feedInput(bytes,0,bytes.length); feeder.endOfInput();
            return drain(p,bytes,null);
        }
    }
}
