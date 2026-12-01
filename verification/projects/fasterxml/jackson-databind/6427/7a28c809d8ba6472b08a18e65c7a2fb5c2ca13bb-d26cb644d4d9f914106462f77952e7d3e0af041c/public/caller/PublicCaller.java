import com.fasterxml.jackson.annotation.*;
import tools.jackson.databind.json.JsonMapper;
import java.util.Arrays;

public class PublicCaller {
    public static class Items {final Object[] args;@JsonCreator(mode=JsonCreator.Mode.DELEGATING) public Items(Object... args){this.args=args;}}
    public static class Props {final int id;final String[] args;@JsonCreator public Props(@JsonProperty("id")int id,@JsonProperty("args")String... args){this.id=id;this.args=args;}}
    public static class Factory {final String[] args;private Factory(String[] a){args=a;} @JsonCreator(mode=JsonCreator.Mode.DELEGATING) public static Factory make(String... a){return new Factory(a);}}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonMapper m=new JsonMapper();
        if(q==3){Props p=m.readValue("{\"id\":7,\"args\":[\"a\",\"b\"]}",Props.class);return p.id+","+Arrays.toString(p.args);}
        if(q==4){try{Factory f=m.readValue("[]",Factory.class);return "length="+f.args.length;}catch(tools.jackson.core.JacksonException e){return "mapping failure";}}
        Object[] a=m.readValue(q==1?"[\"a\",1]":"[1,\"a\"]",Items.class).args;
        Object[] values=a.length==1 && a[0] instanceof Object[]?(Object[])a[0]:a;
        StringBuilder b=new StringBuilder().append(a.length);
        for(Object x:values)b.append(",").append(x.getClass().getSimpleName()).append("=").append(x);
        return b.toString();
    }
}
