package litmus;

public final class Mailbox {
    private int payload;
    private volatile int ready;
    private int x;
    private int y;

    public void publish() {
        payload = 42;
        ready = 1;
    }

    public int observe() {
        if (ready == 0) {
            return -1;
        }
        return payload;
    }

    public int left() {
        x = 1;
        return y;
    }

    public int right() {
        y = 1;
        return x;
    }

    public static int serial(int selector) {
        Mailbox box = new Mailbox();
        switch (selector) {
            case 0:
                int initial = box.observe();
                box.publish();
                return initial;
            case 1:
                box.publish();
                return box.observe();
            case 2:
                return 10 * box.left() + box.right();
            case 3:
                int rightFirst = box.right();
                return 10 * box.left() + rightFirst;
            default:
                throw new IllegalArgumentException();
        }
    }
}
