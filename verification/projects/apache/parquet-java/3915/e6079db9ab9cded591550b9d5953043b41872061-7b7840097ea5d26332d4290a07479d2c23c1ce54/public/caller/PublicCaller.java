import java.util.*;
import org.apache.parquet.io.api.Binary;
import org.apache.parquet.column.statistics.BinaryStatistics;
import static org.mockito.Mockito.*;

public class PublicCaller {
    static String bounds(BinaryStatistics stats){return stats.genericGetMin().getBytes()[0]+","+stats.genericGetMax().getBytes()[0];}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        BinaryStatistics stats=new BinaryStatistics();
        if(q==4) {
            byte[] mutable={10};Binary reused=Binary.fromReusedByteArray(mutable);stats.updateStats(reused);
            mutable[0]=30;stats.updateStats(reused);String first=bounds(stats);mutable[0]=20;
            return first+"|"+bounds(stats);
        }
        Binary low=spy(Binary.fromConstantByteArray(new byte[]{10})),high=spy(Binary.fromConstantByteArray(new byte[]{30}));
        stats.updateStats(low);stats.updateStats(high);
        clearInvocations(low,high);
        if(q==3)stats.updateStats(Binary.fromConstantByteArray(new byte[]{10}));
        else {stats.updateStats(q==2?high:low);stats.updateStats(q==2?low:high);}
        boolean compared=!mockingDetails(low).getInvocations().isEmpty() || !mockingDetails(high).getInvocations().isEmpty();
        return compared+"|"+(stats.genericGetMin()==low)+"|"+(stats.genericGetMax()==high)+"|"+bounds(stats);
    }
}
