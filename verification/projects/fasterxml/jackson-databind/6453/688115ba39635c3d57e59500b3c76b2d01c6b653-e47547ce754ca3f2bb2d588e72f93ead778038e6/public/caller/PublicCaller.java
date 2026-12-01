import java.util.*;
import com.fasterxml.jackson.annotation.*;
import tools.jackson.core.JsonGenerator;
import tools.jackson.databind.*;
import tools.jackson.databind.annotation.JsonSerialize;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.module.SimpleModule;
import tools.jackson.databind.ser.std.StdScalarSerializer;
import tools.jackson.databind.util.StdConverter;

public class PublicCaller {
    static class A {} static class B {}
    @JsonSerialize(converter=ToObject.class) public static class Input {
        final Object value; Input(Object v){value=v;}
    }
    public static class ToObject extends StdConverter<Input,Object> { public Object convert(Input v){return v.value;} }
    public static class DateObject extends StdConverter<Date,Object> { public Object convert(Date v){return v;} }
    public static class Dates {
        @JsonSerialize(converter=DateObject.class) @JsonFormat(pattern="HH:mm") public Date stamp=new Date(0);
    }
    @JsonPropertyOrder({"first","second"}) public static class Pair {
        public Input first=new Input(new A()),second=new Input(new A());
    }
    static class Counting<T> extends StdScalarSerializer<T> {
        final String id; final List<String> calls;
        Counting(Class<T> type,String id,List<String> calls){super(type);this.id=id;this.calls=calls;}
        public ValueSerializer<?> createContextual(SerializationContext context,BeanProperty p) {
            calls.add(id+(p==null?"":":"+p.getName())); return this;
        }
        public void serialize(T value,JsonGenerator gen,SerializationContext context){gen.writeString(id);}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> calls=new ArrayList<>();
        SimpleModule module=new SimpleModule();
        module.addSerializer(A.class,new Counting<>(A.class,"A",calls));
        module.addSerializer(B.class,new Counting<>(B.class,"B",calls));
        JsonMapper mapper=JsonMapper.builder().addModule(module).build();
        if(q==5) {
            Dates holder=new Dates();
            return mapper.writer().with(TimeZone.getTimeZone("UTC")).writeValueAsString(holder)+"|"
                    +mapper.writer().with(TimeZone.getTimeZone("GMT+02:00")).writeValueAsString(holder);
        }
        if(q==4) return mapper.writeValueAsString(List.of(new Pair(),new Pair()))+"|"+calls;
        A a=new A(); B b=new B();
        Object[] input=q==1?new Object[]{a,a,b}:q==2?new Object[]{b,a,a}:new Object[]{null,a,null};
        List<Input> wrappers=new ArrayList<>();
        for(Object x:input)wrappers.add(new Input(x));
        return mapper.writeValueAsString(wrappers)+"|"+calls;
    }
}
