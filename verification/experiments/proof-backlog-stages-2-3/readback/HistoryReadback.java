/** Fresh, uninstrumented public history on the exact integer model. */
public final class HistoryReadback {
    public static void main(String[] args) throws Exception {
        long[] slots = new long[args.length-1];
        for (int i=0; i<slots.length; i++) slots[i]=Long.parseLong(args[i+1]);
        try {
            System.out.println(Readback.inspect(args[0],slots));
        } catch (Exception ex) {
            System.out.println("history threw "+ex.getClass().getName()+" at "+ex.getStackTrace()[0]);
        }
    }
}
