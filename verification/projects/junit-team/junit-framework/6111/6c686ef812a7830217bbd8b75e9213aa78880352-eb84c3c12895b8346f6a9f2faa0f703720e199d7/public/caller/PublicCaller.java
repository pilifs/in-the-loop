import org.junit.platform.engine.ConfigurationParameters;
import org.junit.platform.engine.support.hierarchical.*;
import java.util.*;

public class PublicCaller {
    static String describe(String factor,String max) {
        Map<String,String> v=Map.of("dynamic.factor",factor,"dynamic.max-pool-size-factor",max);
        ConfigurationParameters params=new ConfigurationParameters() {
            public Optional<String> get(String k){return Optional.ofNullable(v.get(k));}
            public Optional<Boolean> getBoolean(String k){return get(k).map(Boolean::valueOf);}
            public Set<String> keySet(){return v.keySet();} public int size(){return v.size();}
        };
        try{
            var c=DefaultParallelExecutionConfigurationStrategy.DYNAMIC.createConfiguration(params);
            return (c.getMaxPoolSize()==c.getParallelism()?"equal":Integer.toString(c.getMaxPoolSize()))+","+(c.getParallelism()>0);
        }catch(org.junit.platform.commons.PreconditionViolationException e){
            String msg=e.getMessage();int i=msg.indexOf("'"),j=msg.indexOf("'",i+1);
            return msg.substring(i+1,j)+","+(msg.contains("dynamic.max-pool-size-factor")?"key":"wrong key")+","+
                   (msg.contains("greater than or equal to 1")?"bound":"wrong bound");
        }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String factor=q==4?"3":"2";
        String max=q==2?"0.25":q==3?"1":q==5?"4294967296":"0.5";
        if(q==4)return describe("2",max)+"|"+describe(factor,max);
        return describe(factor,max);
    }
}
