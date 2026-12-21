import org.apache.commons.lang3.BitField;

class Readback {
    static String inspect(String name, long[] v) {
        if (name.equals("highNibble")) {
            long x=v[0];
            return new BitField(0xF000000000000000L).getValue(x)+" expected="+Long.divideUnsigned(x,1L<<60);
        }
        int x=(int)v[0];
        return new BitField(0xff000000).getValue(x)+" expected="+Integer.toUnsignedLong(x)/16777216L;
    }
}
