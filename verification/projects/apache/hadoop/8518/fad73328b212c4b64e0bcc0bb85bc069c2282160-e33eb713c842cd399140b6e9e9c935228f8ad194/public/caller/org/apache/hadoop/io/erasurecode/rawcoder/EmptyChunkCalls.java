package org.apache.hadoop.io.erasurecode.rawcoder;

import java.lang.reflect.Field;

/**
 * The package-local boundary of the Hadoop #8518 histories. CoderUtil.getEmptyChunk(int) is package-private, so
 * this class stands in its package and calls the original method as it is. It also reads how long the cached
 * array is by a field read alone, which calls nothing of CoderUtil and therefore cannot grow or repair the cache.
 */
public final class EmptyChunkCalls {
    private EmptyChunkCalls() { }

    /** The array the original helper returns for this least length. */
    public static byte[] emptyChunk(int leastLength) {
        return CoderUtil.getEmptyChunk(leastLength);
    }

    /** The length of the array the private static field holds now. The first read initializes the class. */
    public static int capacity() throws ReflectiveOperationException {
        Field cache = CoderUtil.class.getDeclaredField("emptyChunk");
        cache.setAccessible(true);
        return ((byte[]) cache.get(null)).length;
    }
}
