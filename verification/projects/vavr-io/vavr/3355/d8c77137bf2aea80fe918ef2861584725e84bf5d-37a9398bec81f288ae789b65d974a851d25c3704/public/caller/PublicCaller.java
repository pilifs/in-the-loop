import io.vavr.collection.TreeSet;
import java.util.Comparator;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Comparator<Integer> c = Comparator.naturalOrder();
        TreeSet<Integer> a=TreeSet.of(c,56,31,20,10,6,42,11,28,23), b=TreeSet.of(c,32,19);
        TreeSet<Integer> result=q==3?a:q==2?b.diff(a):a.diff(b);
        String before=result.toJavaList().toString();
        if(q==4) {
            String union,intersect;
            try { union=result.union(TreeSet.of(c,0)).toJavaList().toString(); } catch(RuntimeException e){union=e.getClass().getSimpleName();}
            try { intersect=a.diff(b).intersect(TreeSet.of(c,0)).toJavaList().toString(); } catch(RuntimeException e){intersect=e.getClass().getSimpleName();}
            return union+"|"+result.toJavaList()+"|"+intersect;
        }
        TreeSet<Integer> live=result;
        try { for(int i: result) live=live.remove(i); return before+"|"+live.isEmpty()+"|"+result.toJavaList(); }
        catch(RuntimeException e){ return before+"|"+e.getClass().getSimpleName(); }
    }
}
