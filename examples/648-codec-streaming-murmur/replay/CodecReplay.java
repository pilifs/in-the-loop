import java.util.Arrays;
import org.apache.commons.codec.digest.MurmurHash3;

public final class CodecReplay {
    public static void main(String[] args) {
        byte[] source = {(byte)0xff,2,3,(byte)0x80,5,6,7,8};
        boolean vector = MurmurHash3.hash32x86(source,0,1,0) == 0xfd6cf10d;
        for (int seed : new int[]{0,-1,0x12345678}) {
            int count = 0, wrong = 0, different = 0;
            for (int n=0; n<=8; n++) {
                byte[] a=Arrays.copyOf(source,n);
                for (int i=0; i<=n; i++) {
                    for (int j=i; j<=n; j++) {
                        byte[] initial=a.clone();
                        int size=j-i, split=size/2;
                        int expected=MurmurHash3.hash32x86(initial,i,size,seed);
                        MurmurHash3.IncrementalHash32x86 h=new MurmurHash3.IncrementalHash32x86();
                        h.start(seed); h.add(a,i,split); h.add(a,i+split,size-split);
                        boolean direct=h.end()==expected && h.end()==expected && Arrays.equals(a,initial);
                        if (!direct) wrong++;
                        if (Incremental.chunks(a,i,size,split,seed)!=direct) different++;
                        h.start(~seed); h.add(a,0,i); h.start(seed);
                        h.add(a,0,i); h.add(a,i,j-i); h.add(a,j,n-j);
                        expected=MurmurHash3.hash32x86(a,0,n,seed);
                        direct=h.end()==expected && h.end()==expected;
                        if (!direct) wrong++;
                        if (Incremental.resetThree(a,i,j,seed)!=direct) different++;
                        count+=2;
                    }
                }
            }
            System.out.printf("{\"seed\":%d,\"cases\":%d,\"wrong\":%d,\"disagreements\":%d,\"vector\":%b}%n",
                    seed,count,wrong,different,vector);
        }
    }
}
