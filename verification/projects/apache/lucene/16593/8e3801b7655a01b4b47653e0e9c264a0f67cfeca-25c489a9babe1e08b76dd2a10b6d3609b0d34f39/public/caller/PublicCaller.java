import java.util.*;
import org.apache.lucene.util.*;

public class PublicCaller {
    static Bits mask(int missing,boolean sparse) {
        if(sparse) {
            SparseFixedBitSet deleted=new SparseFixedBitSet(68); deleted.set(missing);
            return SparseLiveDocs.builder(deleted,68).build();
        }
        FixedBitSet bits=new FixedBitSet(68); bits.set(0,68);
        if(missing>=0) bits.clear(missing);
        return DenseLiveDocs.builder(bits,68).build();
    }
    static List<Integer> live(FixedBitSet window) {
        List<Integer> result=new ArrayList<>();
        for(int i=0;i<window.length();i++) if(window.get(i))result.add(i);
        return result;
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Bits a=mask(q==3?-1:65,q==4), b=mask(66,q==4);
        FixedBitSet window=new FixedBitSet(4); window.set(0,4);
        String check="";
        if(q==4) {
            List<Boolean> aa=new ArrayList<>(),bb=new ArrayList<>();
            for(int i=64;i<=67;i++) { aa.add(a.get(i)); bb.add(b.get(i)); }
            check=aa+"|"+bb+"|";
        }
        (q==2?b:a).applyMask(window,64);
        String first=live(window).toString();
        if(q==3)return first;
        (q==2?a:b).applyMask(window,64);
        return check+first+"|"+live(window);
    }
}
