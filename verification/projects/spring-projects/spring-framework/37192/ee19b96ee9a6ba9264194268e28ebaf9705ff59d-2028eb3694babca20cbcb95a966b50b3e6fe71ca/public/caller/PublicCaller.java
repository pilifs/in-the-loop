import java.util.*;
import org.springframework.util.MimeType;
import org.springframework.http.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==5)return new MediaType("text","plain",Map.of("q","0.1234")).toString();
        if(q==4) {
            MediaType original=MediaType.parseMediaType("text/plain;Q=0.5");
            MediaType copy=original.removeQualityValue();
            String invalid;
            try {MediaType.parseMediaType("text/plain;Q=1.1"); invalid="accepted";}
            catch(InvalidMediaTypeException e){invalid=e.getClass().getSimpleName();}
            return copy.getParameter("q")+"|"+copy.getQualityValue()+"|"+original.getQualityValue()+"|"+invalid;
        }
        MimeType a=MimeType.valueOf(q==3?"text/plain;profile=A":"text/plain;Charset=UTF-8");
        MimeType b=MimeType.valueOf(q==3?"text/plain;PROFILE=B":"text/plain;charset=utf-8");
        if(q==2){MimeType t=a;a=b;b=t;}
        return a.equals(b)+"|"+Integer.signum(a.compareTo(b))+(q!=3?"|"+(a.hashCode()==b.hashCode()):"");
    }
}
