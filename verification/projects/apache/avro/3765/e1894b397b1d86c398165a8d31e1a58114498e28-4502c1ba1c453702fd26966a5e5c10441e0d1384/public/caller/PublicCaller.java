import java.util.*;
import java.lang.reflect.Field;
import org.apache.avro.*;
import org.apache.avro.reflect.ReflectData;

public class PublicCaller {
    public interface AB { void put(A a,B b); }
    public interface BA { void put(B b,A a); }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> calls=new ArrayList<>();
        ReflectData model=q==4?new ReflectData():new ReflectData() {
            protected Schema createFieldSchema(Field f, Map<String,Schema> names) {
                if(f.getName().equals("child")) calls.add(f.getDeclaringClass().getSimpleName()+":"+names.containsKey(f.getDeclaringClass().getName()));
                return super.createFieldSchema(f,names);
            }
        };
        if(q==3)return model.getSchema(int.class).getType()+"|"+calls;
        Protocol protocol = model.getProtocol(q==2?BA.class:AB.class);
        List<String> types=new ArrayList<>(), request=new ArrayList<>();
        for(Schema s:protocol.getTypes())types.add(s.getName());
        for(Schema.Field f:protocol.getMessages().get("put").getRequest().getFields())request.add(f.schema().getName());
        if(q==4) {
            List<String> fields=new ArrayList<>();
            for(Schema s:protocol.getTypes())if(s.getField("child")!=null){
                Schema leaf=s.getField("child").schema(); fields.add(leaf.getFullName()+":"+leaf.getField("value").schema().getType().name());
            }
            return types+"|"+fields;
        }
        return calls+"|"+types+"|"+request;
    }
}

class A { public Leaf child; }
class B { public Leaf child; }
class Leaf { public int value; }
