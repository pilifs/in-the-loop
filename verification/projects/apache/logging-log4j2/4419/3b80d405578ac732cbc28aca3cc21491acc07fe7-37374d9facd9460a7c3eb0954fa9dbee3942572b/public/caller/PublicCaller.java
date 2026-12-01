import java.util.*;
import org.apache.logging.log4j.Level;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.core.LoggerContext;
import org.apache.logging.log4j.core.config.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        LoggerContext ctx=q==4?(LoggerContext)LogManager.getContext(false):new LoggerContext("depth-context");
        try {
            if(q!=4)ctx.start(new DefaultConfiguration());
            Configuration cfg=ctx.getConfiguration();
            if(q==4) {
                List<String> names=List.of("com.foo","com.foo.child","com.foobar","com.foobar.child");
                for(String n:names) cfg.addLogger(n,new LoggerConfig(n,Level.INFO,true));
                ctx.updateLoggers(); Configurator.setAllLevels("com.foo",Level.TRACE);
                List<Level> levels=new ArrayList<>();for(String n:names)levels.add(ctx.getLogger(n).getLevel());
                return levels.toString();
            }
            String key="p.alias"; LoggerConfig original=new LoggerConfig(q==3?key:"p.other",Level.INFO,true);
            cfg.addLogger(key,original);ctx.updateLoggers(); int count=cfg.getLoggers().size();
            var logger=ctx.getLogger(key);
            List<Boolean> flags=new ArrayList<>();
            for(boolean flag:q==2?new boolean[]{true,false}:new boolean[]{false,true}) {
                cfg.setLoggerAdditive(logger,flag); flags.add(original.isAdditive());
                if(cfg.getLoggers().get(key)!=original || cfg.getLoggers().size()!=count)return "mapping changed|"+flags;
            }
            return flags.toString();
        } finally {ctx.stop();}
    }
}
