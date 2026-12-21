import org.apache.commons.lang3.ArrayUtils;

class Readback {
    static String inspect(String name,long[] v) {
        if(name.equals("wrong")) v=new long[]{2,v[0],0x7ff8000000000001L,0xfff8000000000002L};
        if(name.equals("control")) v=new long[]{4,v[0],0x7ff8000000000000L,0x4010000000000000L,0x7ff8000000000000L,0x4022000000000000L};
        int n=(int)v[0],start=(int)v[1];
        String bits="";
        if(name.equals("floats")) {
            float[] a=new float[n];
            for(int j=0;j<n;j++) {
                int raw=(int)v[j+2];
                a[j]=Float.intBitsToFloat(Study.nan32(raw)?raw|0x400000:raw);
            }
            int result=ArrayUtils.lastIndexOf(a,Float.NaN,start);
            for (float x:a) bits+=String.format(" %08x",Float.floatToRawIntBits(x));
            return result+" bitsAfter="+bits;
        }
        double[] a=new double[n];
        for(int j=0;j<n;j++) {
            long raw=v[j+2];
            a[j]=Double.longBitsToDouble(Study.nan(raw)?raw|0x8000000000000L:raw);
        }
        int result=name.equals("tolerance")?ArrayUtils.lastIndexOf(a,Double.NaN,start,0d):
                ArrayUtils.lastIndexOf(a,name.equals("control")?4d:Double.NaN,start);
        for(double x:a) bits+=String.format(" %016x",Double.doubleToRawLongBits(x));
        return result+" bitsAfter="+bits;
    }
}
