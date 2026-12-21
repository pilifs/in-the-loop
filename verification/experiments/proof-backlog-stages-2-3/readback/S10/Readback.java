import org.apache.commons.lang3.StringUtils;
import java.util.Arrays;

class Readback {
    static String inspect(String name,long[] v) {
        String text;
        int m,budget;
        if(v.length==1) {
            text=name.equals("wrong")?"a\ud83d\ude00bc":"abcde";
            m=1; budget=(int)v[0];
        } else {
            text=Study.text((int)v[0],(int)v[3],(int)v[4],(int)v[5],(int)v[6],(int)v[7],(int)v[8],(int)v[9]);
            m=(int)v[1]; budget=(int)v[2];
        }
        String out=StringUtils.abbreviateMiddle(text,m==1?".":"..",budget);
        return Arrays.toString(text.chars().toArray())+" -> "+Arrays.toString(out.chars().toArray())+
                " codePoints="+Arrays.toString(out.codePoints().toArray());
    }
}
