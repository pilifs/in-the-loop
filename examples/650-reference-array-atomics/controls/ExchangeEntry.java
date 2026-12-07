import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class ExchangeEntry {
    private static final VarHandle ELEMENT = MethodHandles.arrayElementVarHandle(Object[].class);
    private final Object[] cells = {"left", "middle"};
    private final Object[] other = {"other-left", "other-middle"};
    private final int index;
    private final int neighbor;
    private int mutable;

    ExchangeEntry(int index) {
        this.index = index;
        this.neighbor = 1 - index;
        this.mutable = index;
    }

    public Object take() {
        return ELEMENT.getAndSet(cells, index, (Object) null);
    }

    public Object otherArray() {
        return ELEMENT.getAndSet(other, index, (Object) null);
    }

    public Object otherIndex() {
        return ELEMENT.getAndSet(cells, neighbor, (Object) null);
    }

    public Object mutableIndex() {
        return ELEMENT.getAndSet(cells, mutable, (Object) null);
    }

    public static void main(String[] args) throws Exception {
        var type = ExchangeEntry.class;
        try (var stream = type.getResourceAsStream("/ExchangeEntry.class")) {
            var hash = java.security.MessageDigest.getInstance("SHA-256").digest(stream.readAllBytes());
            System.out.println("class=" + java.util.HexFormat.of().formatHex(hash));
        }
        var r = new ExchangeEntry(1);
        var s = new ExchangeEntry(0);
        boolean access = ELEMENT.coordinateTypes().equals(java.util.List.of(Object[].class, int.class))
                && ELEMENT.varType() == Object.class && ELEMENT.isAccessModeSupported(VarHandle.AccessMode.GET_AND_SET);
        System.out.println("bound=" + access + ",distinct=" + (r.cells != r.other && r.cells != s.cells)
                + ",index=" + r.index + ",length=" + r.cells.length);
        System.out.println("take=" + r.take() + ",again=" + r.take() + ",neighbor=" + r.cells[0]);
        System.out.println("other-array=" + r.otherArray() + ",other-index=" + r.otherIndex());
        System.out.println("separate=" + s.take() + ",neighbor=" + s.cells[1]);
        s.mutable = 1;
        System.out.println("mutable=" + s.mutableIndex());
    }
}
