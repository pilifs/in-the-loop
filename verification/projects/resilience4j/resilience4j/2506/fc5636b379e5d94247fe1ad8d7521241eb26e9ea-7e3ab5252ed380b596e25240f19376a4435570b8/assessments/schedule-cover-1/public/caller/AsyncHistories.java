import java.time.Duration;
import java.util.concurrent.CompletableFuture;

/**
 * The histories that call acquirePermissionAsync() from one thread: every step is a public call that has returned
 * before the next begins. Lines are as PermitHistories describes them. The holder H takes the permit with
 * acquirePermission() before a recorder is attached, so its own permitted event is in no log; W1 and W2 are the
 * futures of two acquirePermissionAsync() calls made in that order while H holds the permit.
 *
 * A recorder that throws appends its letter first and then throws one retained object, so the log shows the event
 * and the thrown object can be compared by identity with what the releasing or acquiring caller catches.
 */
final class AsyncHistories {
    static String run(String history) {
        switch (history) {
            case "cancel-then-release": return cancelThenRelease();
            case "release-then-cancel": return releaseThenCancel();
            case "reentrant-release": return reentrant(0, false, true);
            case "permitted-listener-throws-twice": return reentrant(2, false, false);
            case "permitted-listener-throws-once": return reentrant(1, false, false);
            case "later-waiter-after-two-throws": return reentrant(2, true, false);
            case "later-waiter-after-one-throw": return reentrant(1, true, false);
            case "finished-listener-throws": return finishedListenerThrows(0, false);
            case "caller-without-future": return finishedListenerThrows(1, true);
            case "caller-with-future": return finishedListenerThrows(0, true);
            case "permitted-listener-throws-unqueued": return unqueued();
            case "permitted-listener-error": return listenerError();
            default: throw new IllegalArgumentException("no history " + history);
        }
    }

    @SuppressWarnings("unchecked")
    static CompletableFuture<Void> queued(PermitHistories.Run r, int i) {
        CompletableFuture<Void> future = r.b.acquirePermissionAsync();
        r.w[i] = future;
        return future;
    }

    /** H holds the permit, the three recorders are attached, then W1 and W2 are queued. */
    static PermitHistories.Run twoWaiters() {
        PermitHistories.Run r = new PermitHistories.Run(PermitHistories.DAY);
        r.b.acquirePermission();
        r.record();
        CompletableFuture<Void> w1 = queued(r, 1), w2 = queued(r, 2);
        r.mark(w1 != w2 ? "queued" : "queued(one future twice)");
        return r;
    }

    /** X4.1: W1 is withdrawn before H returns the permit. */
    static String cancelThenRelease() {
        PermitHistories.Run r = twoWaiters();
        boolean cancelled = r.w[1].cancel(false);
        r.mark("cancel->" + cancelled);
        r.b.releasePermission();
        r.mark("release");
        String head = "cancel=" + cancelled + " W1=" + PermitHistories.state(r.w[1]) + " W2=" + PermitHistories.state(r.w[2]) + " available=" + r.available();
        for (int i = 1; i <= 2; i++) if (PermitHistories.state(r.w[i]).equals("granted")) r.giveBack(i);
        return head + "," + r.available() + " events=" + r.log() + " | " + r.trail;
    }

    /** X4.2: H returns the permit before W1's cancel. */
    static String releaseThenCancel() {
        PermitHistories.Run r = twoWaiters();
        r.b.releasePermission();
        r.mark("release");
        StringBuilder counts = new StringBuilder().append(r.available());
        boolean cancelled = r.w[1].cancel(false);
        r.mark("cancel->" + cancelled);
        String first = PermitHistories.state(r.w[1]), second = PermitHistories.state(r.w[2]);
        for (int i = 1; i <= 2; i++) {
            if (!PermitHistories.state(r.w[i]).equals("granted")) continue;
            r.giveBack(i);
            counts.append(',').append(r.available());
            if (i == 1) second += "," + PermitHistories.state(r.w[2]);
        }
        return "cancel=" + cancelled + " W1=" + first + " W2=" + second + " available=" + counts + " events=" + r.log() + " | " + r.trail;
    }

    /**
     * X4.5 and X4.10 to X4.13: W1's own continuation (thenRun, so it runs inside W1's completion) marks "enter",
     * returns W1's permit with releasePermission(), reads W2 and the count, and marks "exit"; W2's continuation marks
     * "W2-success". The permitted recorder throws on its first `throwing` invocations. With `later`, the history goes
     * on after W2 has returned its permit: a holder H2 acquires synchronously, W3 is queued, H2 returns the permit,
     * W4 is queued, and then every grant is returned and every request still pending is withdrawn.
     */
    static String reentrant(int throwing, boolean later, boolean cancel) {
        PermitHistories.Run r = new PermitHistories.Run(PermitHistories.DAY);
        r.logName = "trace";
        r.b.acquirePermission();
        IllegalStateException own = new IllegalStateException("permitted listener");
        int[] left = {throwing};
        r.b.getEventPublisher().onCallPermitted(event -> {
            r.log.add(r.event("P", event));
            if (left[0]-- > 0) throw own;
        });
        r.b.getEventPublisher().onCallRejected(event -> r.log.add(r.event("R", event)));
        r.b.getEventPublisher().onCallFinished(event -> r.log.add(r.event("F", event)));
        CompletableFuture<Void> w1 = queued(r, 1), w2 = queued(r, 2);
        String[] exit = {"not run"};
        w1.thenRun(() -> {
            r.log.add("enter");
            r.b.releasePermission();
            r.returned[1] = true;
            exit[0] = "W2=" + PermitHistories.state(w2) + " available=" + r.available();
            r.log.add("exit");
        });
        w2.thenRun(() -> r.log.add("W2-success"));
        r.mark("queued");
        Throwable thrown = PermitHistories.thrownBy(r.b::releasePermission);
        r.mark("release->" + PermitHistories.outcome(thrown, own));
        int held = r.available();
        String head;
        if (cancel) {
            boolean cancelled = w1.cancel(false);
            r.mark("cancel->" + cancelled);
            head = "trace=" + r.log() + " cancel=" + cancelled + " available=" + held;
        } else {
            head = "release=" + PermitHistories.type(thrown) + " sameException=" + (thrown == own) + " W1=" + PermitHistories.state(w1) + " W2=" + PermitHistories.state(w2)
                    + " trace=" + r.log() + " available=";
        }
        if (PermitHistories.state(w2).equals("granted")) r.giveBack(2);
        head += (cancel ? "," : "") + r.available();
        if (later) {
            r.b.acquirePermission();
            r.mark("H2:acquire");
            CompletableFuture<Void> w3 = queued(r, 3);
            r.mark("W3 queued");
            Throwable again = PermitHistories.thrownBy(r.b::releasePermission);
            r.mark("H2:release->" + PermitHistories.outcome(again, own));
            head = "first-release=" + PermitHistories.type(thrown) + " W3=" + PermitHistories.state(w3) + " available=" + r.available();
            CompletableFuture<Void> w4 = queued(r, 4);
            r.mark("W4 queued");
            head += " W4=" + PermitHistories.state(w4);
            for (int i = 3; i <= 4; i++) {
                if (PermitHistories.state(r.w[i]).equals("granted")) r.giveBack(i);
                else if (PermitHistories.state(r.w[i]).equals("pending")) r.mark("withdraw(W" + i + ")->" + r.w[i].cancel(false));
            }
            head += " settled-available=" + r.available();
        }
        return head + " | at-exit[" + exit[0] + "] " + r.trail;
    }

    /**
     * X4.8, X4.15 and X4.16: only W1 is queued, and the finished recorder throws after logging F, so H's onComplete()
     * throws. With `secondCaller`, a second acquirePermissionAsync() follows (its future, if the call returns one, is
     * W2) with a permitted recorder that throws on its first `permittedThrows` invocations, and then W1's owner
     * returns its permit.
     */
    static String finishedListenerThrows(int permittedThrows, boolean secondCaller) {
        PermitHistories.Run r = new PermitHistories.Run(PermitHistories.DAY);
        r.b.acquirePermission();
        IllegalStateException finished = new IllegalStateException("finished listener"), permitted = new IllegalStateException("permitted listener");
        r.b.getEventPublisher().onCallFinished(event -> {
            r.log.add(r.event("F", event));
            throw finished;
        });
        int[] left = {permittedThrows};
        if (secondCaller) {
            r.b.getEventPublisher().onCallPermitted(event -> {
                r.log.add(r.event("P", event));
                if (left[0]-- > 0) throw permitted;
            });
            r.b.getEventPublisher().onCallRejected(event -> r.log.add(r.event("R", event)));
        }
        CompletableFuture<Void> w1 = queued(r, 1);
        r.mark("queued");
        Throwable thrown = PermitHistories.thrownBy(r.b::onComplete);
        r.mark("onComplete->" + PermitHistories.outcome(thrown, finished));
        if (!secondCaller) {
            String head = "sameException=" + (thrown == finished) + " W1=" + PermitHistories.state(w1) + " available=" + r.available() + " events=" + r.log();
            if (PermitHistories.state(w1).equals("pending")) r.mark("withdraw(W1)->" + w1.cancel(false));
            return head + " | " + r.trail;
        }
        Throwable second = PermitHistories.thrownBy(() -> queued(r, 2));
        r.mark("second-call->" + (second == null ? "future" : PermitHistories.outcome(second, permitted)));
        String head = "second-call=" + PermitHistories.type(second) + " future=" + (r.w[2] == null ? "none" : "W2") + " available=" + r.available();
        if (PermitHistories.state(w1).equals("granted")) r.giveBack(1);
        head += "," + r.available() + " owners-after-W1-returns=" + r.owners();
        if (r.w[2] != null && PermitHistories.state(r.w[2]).equals("granted")) r.giveBack(2);
        return head + " events=" + r.log() + " | " + r.trail;
    }

    /** X4.9: an idle bulkhead with zero wait, and a permitted recorder that throws after logging P. */
    static String unqueued() {
        PermitHistories.Run r = new PermitHistories.Run(Duration.ZERO);
        IllegalStateException own = new IllegalStateException("permitted listener");
        r.b.getEventPublisher().onCallPermitted(event -> {
            r.log.add(r.event("P", event));
            throw own;
        });
        r.b.getEventPublisher().onCallRejected(event -> r.log.add(r.event("R", event)));
        r.mark("start");
        Object[] got = new Object[2];
        Throwable first = PermitHistories.thrownBy(() -> got[0] = r.b.acquirePermissionAsync());
        int after = r.available();
        r.mark("first->" + (first == null ? "future(" + PermitHistories.state((CompletableFuture<?>) got[0]) + ")" : PermitHistories.outcome(first, own)));
        Throwable again = PermitHistories.thrownBy(() -> got[1] = r.b.acquirePermissionAsync());
        String second = again != null ? PermitHistories.outcome(again, own) : "future(" + PermitHistories.state((CompletableFuture<?>) got[1]) + ")";
        r.mark("second->" + second);
        String cause = again != null ? "no-future" : second.startsWith("future(rejected(") || second.startsWith("future(failed(")
                ? second.substring(second.indexOf("ed(") + 3, second.length() - 2) : second;
        return "sameException=" + (first == own) + " first=" + (got[0] == null ? "no-future" : "future") + " available=" + after + " second=" + cause
                + " events=" + r.log() + " | " + r.trail;
    }

    /** X4.14: the permitted recorder throws one retained AssertionError on the first grant. */
    static String listenerError() {
        PermitHistories.Run r = new PermitHistories.Run(PermitHistories.DAY);
        r.b.acquirePermission();
        AssertionError own = new AssertionError("permitted listener");
        int[] left = {1};
        r.b.getEventPublisher().onCallPermitted(event -> {
            r.log.add(r.event("P", event));
            if (left[0]-- > 0) throw own;
        });
        r.b.getEventPublisher().onCallRejected(event -> r.log.add(r.event("R", event)));
        r.b.getEventPublisher().onCallFinished(event -> r.log.add(r.event("F", event)));
        CompletableFuture<Void> w1 = queued(r, 1), w2 = queued(r, 2);
        r.mark("queued");
        Throwable thrown = PermitHistories.thrownBy(r.b::releasePermission);
        r.mark("release->" + PermitHistories.outcome(thrown, own));
        String head = "release=" + PermitHistories.type(thrown) + " sameError=" + (thrown == own) + " W1=" + PermitHistories.state(w1) + " W2=" + PermitHistories.state(w2);
        StringBuilder counts = new StringBuilder().append(r.available());
        if (PermitHistories.state(w1).equals("granted")) r.giveBack(1);
        head += "," + PermitHistories.state(w2);
        counts.append(',').append(r.available());
        String events = r.log();
        if (PermitHistories.state(w2).equals("granted")) r.giveBack(2);
        else if (PermitHistories.state(w2).equals("pending")) r.mark("withdraw(W2)->" + w2.cancel(false));
        return head + " available=" + counts + " events=" + events + " | " + r.trail;
    }
}
