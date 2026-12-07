interface DeliveredOwner {}

public final class GuardedDelivery implements DeliveredOwner {
    public interface Sink<T extends DeliveredOwner> {
        void accept(T value);
    }

    public static final class Recorder implements Sink<GuardedDelivery> {
        GuardedDelivery received;
        int entries;

        public void accept(GuardedDelivery value) {
            received = value;
            entries++;
        }
    }

    public void deliver(Sink<GuardedDelivery> saved) {
        if (saved != null) {
            saved.accept(this);
        }
    }

    public void otherArgument(Sink<GuardedDelivery> saved, GuardedDelivery other) {
        if (saved != null) {
            saved.accept(other);
        }
    }

    public void otherReceiver(Sink<GuardedDelivery> saved, Sink<GuardedDelivery> other) {
        if (saved != null) {
            other.accept(this);
        }
    }

    public void inverted(Sink<GuardedDelivery> saved) {
        if (saved == null) {
            saved.accept(this);
        }
    }

    public static void main(String[] args) throws Exception {
        GuardedDelivery owner = new GuardedDelivery();
        GuardedDelivery other = new GuardedDelivery();
        Recorder a = new Recorder();
        Recorder b = new Recorder();
        for (Class<?> type : new Class<?>[]{owner.getClass(), Sink.class, a.getClass(), DeliveredOwner.class}) {
            if (type.getClassLoader() != GuardedDelivery.class.getClassLoader()) {
                throw new AssertionError("different defining loader");
            }
            try (var stream = type.getResourceAsStream("/" + type.getName() + ".class")) {
                byte[] digest = java.security.MessageDigest.getInstance("SHA-256").digest(stream.readAllBytes());
                System.out.println(type.getName() + " " + java.util.HexFormat.of().formatHex(digest));
            }
        }
        owner.deliver(null);
        System.out.println("empty=" + a.entries + "," + b.entries);
        owner.deliver(a);
        owner.deliver(b);
        owner.deliver(a);
        System.out.println("A=" + a.entries + ",owner=" + (a.received == owner));
        System.out.println("B=" + b.entries + ",owner=" + (b.received == owner));
        owner.otherArgument(a, other);
        owner.otherReceiver(a, b);
        owner.inverted(b);
        System.out.println("controls=" + (a.received == other) + "," + b.entries);
    }
}
