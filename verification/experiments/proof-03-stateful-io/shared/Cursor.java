/**
 * An independent account of a bounded sequential source: where the next unit is, and the first one the consumer may
 * not see. It holds positions and no contents, and it never calls the code under test.
 */
final class Cursor {
    final int limit;
    int at;

    Cursor(int at, int limit) {
        this.at = at;
        this.limit = limit;
    }

    int remaining() {
        return limit - at;
    }

    /** What a request may move, given the most its source moves in one call. A request of none or fewer moves nothing. */
    int progress(long request, int most) {
        int k = remaining();
        if (k > most) k = most;
        if (request < k) k = request < 0 ? 0 : (int) request;
        return k;
    }

    void advance(int by) {
        at += by;
    }

    boolean atEnd() {
        return at >= limit;
    }
}
