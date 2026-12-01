import org.apache.logging.log4j.core.util.KeyValuePair;
import org.apache.logging.log4j.core.config.builder.api.ConfigurationBuilderFactory;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String key=q==2?"":q==3?" ":null;
        try {
            if(q==4) {
                KeyValuePair seed=new KeyValuePair("valid","v");
                Object component=ConfigurationBuilderFactory.newConfigurationBuilder().newKeyValuePair(key,seed.getValue());
                return component==null?"null":"component";
            }
            KeyValuePair pair=new KeyValuePair(key,q==3?null:"v");
            return pair.getKey()+"|"+pair.getValue();
        } catch(IllegalArgumentException e){return e.getClass().getSimpleName();}
    }
}
