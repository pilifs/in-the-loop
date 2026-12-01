import java.util.*;
import org.apache.parquet.schema.*;

public class PublicCaller {
    static String shape(MessageType schema) {
        GroupType g=schema.getType("g").asGroupType();List<String> names=new ArrayList<>();
        for(Type field:g.getFields())names.add(field.getName());
        return schema.getName()+":"+names+":"+g.getType("g1").asGroupType().getType("a").asPrimitiveType().getPrimitiveTypeName()
                +":"+(g.containsField("b")?g.getType("b").asPrimitiveType().getPrimitiveTypeName():"absent");
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        MessageType l=MessageTypeParser.parseMessageType("message L { required group g { required group g1 { optional binary a; } } }");
        MessageType r=MessageTypeParser.parseMessageType("message R { required group g { required group g1 { optional int32 a; } optional binary b; } }");
        String left=shape(l),right=shape(r);
        String answer;
        try {
            MessageType merged=(q==2?r:l).union(q==2?l:r,q==3);
            GroupType group=merged.getType("g").asGroupType();
            answer=shape(merged);
            if(q==4)answer+="|"+group.getType("b").equals(group.getType(1))+"|"+group.getType("b").getRepetition();
        } catch(RuntimeException e){answer=e.getClass().getSimpleName();}
        return answer+(q==4?"|"+left.equals(shape(l))+"|"+right.equals(shape(r)):"");
    }
}
