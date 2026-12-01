import java.util.*;
import java.beans.*;
import org.springframework.beans.BeanUtils;

public class PublicCaller {
    public static class Bean {
        public static Long getId(){return 42L;}
        public static boolean isActive(){return true;}
        public String getLabel(){return "L";}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==4) {
            List<String> names=new ArrayList<>();
            for(PropertyDescriptor p:BeanUtils.getPropertyDescriptors(Bean.class))
                if(List.of("active","id","label").contains(p.getName())) names.add(p.getName());
            return names.toString();
        }
        var descriptor=BeanUtils.getPropertyDescriptor(Bean.class,q==1?"id":q==2?"active":"label");
        if(descriptor==null)return "absent";
        var reader=descriptor.getReadMethod();
        return reader.getName()+"|"+java.lang.reflect.Modifier.isStatic(reader.getModifiers())+"|"+reader.invoke(new Bean());
    }
}
