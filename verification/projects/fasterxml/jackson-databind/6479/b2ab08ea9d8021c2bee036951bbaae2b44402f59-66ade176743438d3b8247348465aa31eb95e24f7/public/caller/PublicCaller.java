import tools.jackson.databind.node.POJONode;
import java.math.BigDecimal;
import java.util.concurrent.atomic.AtomicLong;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Number value=q==3?new Number(){
            public double doubleValue(){return 2.5;} public float floatValue(){return 2.5f;}
            public long longValue(){return 2;} public int intValue(){return 2;}
        }:new AtomicLong(q==2?9007199254740992L:9007199254740993L);
        POJONode n = new POJONode(value);
        if(q!=4)return n.asDecimal().stripTrailingZeros().toPlainString();
        return n.asDecimal(BigDecimal.ZERO).stripTrailingZeros().toPlainString()+","+n.asDecimalOpt().isPresent()+","+
               n.asDecimalOpt().get().stripTrailingZeros().toPlainString();
    }
}
