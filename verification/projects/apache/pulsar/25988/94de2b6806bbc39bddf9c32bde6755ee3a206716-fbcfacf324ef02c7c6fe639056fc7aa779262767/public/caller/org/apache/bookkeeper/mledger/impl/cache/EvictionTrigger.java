package org.apache.bookkeeper.mledger.impl.cache;

import java.util.Optional;
import java.util.concurrent.CompletableFuture;

/**
 * The package-level boundary of this comparison. EntryCache.insert reaches the original
 * RangeEntryCacheManagerImpl.triggerEvictionWhenNeeded() through entryAdded and discards what it returns, so the
 * histories that compare the returned futures call the same original method from its own package and hand its
 * result back untouched. Nothing is decided here.
 */
public final class EvictionTrigger {
    private EvictionTrigger() {
    }

    public static Optional<CompletableFuture<Void>> call(RangeEntryCacheManagerImpl manager) {
        return manager.triggerEvictionWhenNeeded();
    }
}
