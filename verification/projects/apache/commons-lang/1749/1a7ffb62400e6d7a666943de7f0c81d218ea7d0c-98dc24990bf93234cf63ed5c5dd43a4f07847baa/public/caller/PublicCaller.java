import org.apache.commons.lang3.BitField;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        BitField mask = new BitField(0xFF000000);
        if (q == 4) {
            BitField nibble = new BitField(0xF000000000000000L);
            long holder = nibble.setValue(0x1234L, 15L);
            return Long.toHexString(holder) + "," + nibble.getValue(holder);
        }
        if (q == 3) return Long.toString(mask.getValue(0xFF123456L));
        return Integer.toString(mask.getValue(q == 1 ? 0xFF123456 : 0x7F123456));
    }
}
