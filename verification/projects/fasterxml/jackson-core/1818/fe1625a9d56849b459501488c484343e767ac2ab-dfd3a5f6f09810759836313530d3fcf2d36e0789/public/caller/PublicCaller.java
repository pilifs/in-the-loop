import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.core.json.JsonReadFeature;
import java.math.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonFactory factory=new JsonFactory();
        if(q==5){
            factory=JsonFactory.builder().enable(JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS).build();
            String direct;
            try(JsonParser p=factory.createParser("NaN")){p.nextToken();try{direct=p.getBigIntegerValue().toString();}catch(RuntimeException e){direct=e.getClass().getSimpleName();}}
            try(JsonParser p=factory.createParser("NaN")){p.nextToken();return direct+","+p.getIntValue()+","+p.getBigIntegerValue();}
        }
        String value=q==3?"123456789012345678901234567890":q==4?"[0.1,-0.0]":q==6?"9007199254740993.0":q==7?"9223372036854775808.0":"0.1";
        try(JsonParser p=factory.createParser(value)){
            p.nextToken();
            if(q==3) return p.getNumberType()+","+(Double.doubleToRawLongBits(p.getDoubleValue())==Double.doubleToRawLongBits(new BigInteger(value).doubleValue()))+","+p.getBigIntegerValue();
            if(q>=6){
                boolean exact=p.getDecimalValue().compareTo(new BigDecimal(value))==0;
                try{return exact+","+p.getLongValue();}catch(com.fasterxml.jackson.core.exc.InputCoercionException e){return exact+",overflow";}
            }
            if(q==4)p.nextToken();
            double d;float f;
            if(q==2){d=p.getDoubleValue();f=p.getFloatValue();}else{f=p.getFloatValue();d=p.getDoubleValue();}
            String result=(Float.floatToRawIntBits(f)==Float.floatToRawIntBits(Float.parseFloat("0.1")))+","+Long.toHexString(Double.doubleToRawLongBits(d));
            if(q==4){p.nextToken();result+=","+Integer.toHexString(Float.floatToRawIntBits(p.getFloatValue()))+","+Long.toHexString(Double.doubleToRawLongBits(p.getDoubleValue()))+","+p.nextToken();}
            return result;
        }
    }
}
