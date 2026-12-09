/**
 * The histories of Resilience4j #2506, one a JVM: who owns the one permit of a semaphore bulkhead when a queued
 * request is granted, withdrawn or expires.
 *
 * The first argument names the history. Three run on both revisions with calls both have (PermitHistories). The
 * others call acquirePermissionAsync(), which the fix adds: from one thread (AsyncHistories), or from actors of a
 * second JVM that this one schedules at the entries of the methods that decide a request (GatedHandoff). The
 * provider classes are loaded here whatever the history, so the launcher's check of where each came from holds for
 * the histories that run in a second JVM too.
 */
public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        for (String provider : new String[] {"io.github.resilience4j.bulkhead.Bulkhead", "io.github.resilience4j.bulkhead.internal.SemaphoreBulkhead",
                                             "io.github.resilience4j.core.EventProcessor"})
            Class.forName(provider);
        switch (args[0]) {
            case "serial-acquire-release": return PermitHistories.serialAcquireRelease();
            case "second-caller": return PermitHistories.secondCaller();
            case "sync-listener-throws": return PermitHistories.syncListenerThrows();
            case "expiry-as-third-contender": return GatedHandoff.expiryHistories();
            case "drain-loses-grant": return GatedHandoff.lostGrantSubjects();
            case "subject-digests": return GatedHandoff.subjectDigests();
            default: return AsyncHistories.run(args[0]);
        }
    }
}
