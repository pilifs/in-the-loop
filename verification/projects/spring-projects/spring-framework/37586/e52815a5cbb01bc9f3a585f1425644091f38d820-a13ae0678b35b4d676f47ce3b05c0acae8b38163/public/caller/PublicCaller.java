import org.springframework.util.NumberUtils;
import org.springframework.core.convert.support.DefaultConversionService;
import java.math.BigInteger;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==4) return new DefaultConversionService().convert(1.0e20,BigInteger.class).toString();
        double value=q==1?0x1.0p63:q==2?-0x1.0p63:-1.75;
        try { Long result=NumberUtils.convertNumberToTargetClass(value,Long.class); return "Long/"+result; }
        catch(IllegalArgumentException e) {return "IllegalArgumentException";}
    }
}
