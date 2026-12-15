import java.util.*;
import org.apache.commons.collections4.MapUtils;

class Readback {
    static String inspect(String name, long[] v) {
        boolean present=v.length==1 || v[0]!=0;
        int stored=(int)v[v.length==1 ? 0 : 1], fallback=(int)v[v.length-1];
        Map<String,Integer> map=new HashMap<>();
        if (present) map.put("k",stored);
        List<String> calls=new ArrayList<>();
        int answer=MapUtils.getIntValue(map,"k",key -> {calls.add(key);return fallback;});
        return answer+" log="+calls+" map="+map+" expected="+(present ? stored : fallback);
    }
}
