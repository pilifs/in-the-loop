package streams;
import java.util.Arrays;
import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHashFactory;

public final class ReleaseReplay {
    private static byte[] input(int n) {
        byte[] a=new byte[n+2]; a[0]=0x55; a[n+1]=(byte)0xaa;
        for (int i=0;i<n;i++) a[i+1]=(byte)(0x80+73*i);
        return a;
    }

    public static void main(String[] args) {
        XXHashFactory f=XXHashFactory.safeInstance();
        boolean vector=f.hash32().hash(new byte[0],0,0,0)==0x02cc5d05;
        for (int seed : new int[]{0,-1}) {
            int base=seed==0?0:131072;
            for (int n=0;n<=17;n++) {
                int total=1<<Math.max(0,n-1), wrong=0, different=0;
                for (int mask=0;mask<total;mask++) {
                    byte[] prefix=input(15), a=input(n), expectedFrame=a.clone();
                    byte[] prefixFrame=prefix.clone();
                    StreamingXXHash32 h=f.newStreamingHash32(seed);
                    h.update(prefix,1,15);
                    boolean direct=h.getValue()==f.hash32().hash(prefixFrame,1,15,seed);
                    h.reset(); h.update(a,1,0);
                    direct &= h.getValue()==f.hash32().hash(expectedFrame,1,0,seed);
                    int start=0;
                    for (int end=1;end<=n;end++) {
                        if (end==n || ((mask >>> (end-1)) & 1)!=0) {
                            h.update(a,1+start,end-start); start=end;
                        }
                    }
                    int expected=f.hash32().hash(expectedFrame,1,n,seed);
                    direct &= h.getValue()==expected;
                    direct &= h.getValue()==expected && Arrays.equals(a,expectedFrame) && Arrays.equals(prefix,prefixFrame);
                    if (!direct) wrong++;
                    if ((Partitions.history(base+mask)==1)!=direct) different++;
                }
                System.out.printf("{\"seed\":%d,\"length\":%d,\"base\":%d,\"cases\":%d,\"wrong\":%d,\"disagreements\":%d,\"vector\":%b}%n",
                        seed,n,base,total,wrong,different,vector);
                base+=total;
            }
        }
    }
}
