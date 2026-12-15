import com.google.common.primitives.Ints;
import java.util.*;

class Readback {
    static String inspect(String name, long[] v) {
        if (name.equals("control")) v=new long[]{3,v[0],1,2,3};
        if (name.equals("wrong")) v=new long[]{7,1,6,Integer.MIN_VALUE,v[0],1,2,3,4,5,8};
        boolean whole=name.equals("whole") || name.equals("control");
        int n=(int)v[0],l=whole?0:(int)v[1],h=whole?n:(int)v[2],d=(int)v[whole?1:3];
        int[] a=new int[n]; List<Integer> model=new ArrayList<>();
        for(int i=0;i<n;i++) { a[i]=(int)v[i+(whole?2:4)]; model.add(a[i]); }
        Collections.rotate(model.subList(l,h),Math.floorMod(d,h-l));
        if (whole) Ints.rotate(a,d);
        else Ints.rotate(a,d,l,h);
        return Arrays.toString(a)+" expected="+model;
    }
}
