import java.util.*;
import java.nio.*;
import org.apache.parquet.bytes.ByteBufferInputStream;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        byte[] input=q==2?new byte[]{2,1}:new byte[]{1,2};
        try(ByteBufferInputStream stream=q==3?ByteBufferInputStream.wrap(ByteBuffer.wrap(new byte[]{1}),ByteBuffer.wrap(new byte[]{2})):
                ByteBufferInputStream.wrap(ByteBuffer.wrap(input))) {
            ByteBuffer dest=ByteBuffer.allocate(8);dest.put((byte)9);
            int count=stream.read(dest);
            if(q==4) {
                dest.put((byte)7);dest.flip();
                List<Byte> consumed=new ArrayList<>();while(dest.hasRemaining())consumed.add(dest.get());
                return consumed.toString();
            }
            return count+"|"+stream.position()+"|"+dest.position()+","+dest.limit()+"|"
                    +Arrays.toString(new byte[]{dest.get(0),dest.get(1),dest.get(2)});
        }
    }
}
