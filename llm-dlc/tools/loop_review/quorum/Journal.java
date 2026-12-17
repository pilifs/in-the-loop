import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.apache.zookeeper.KeeperException;
import org.apache.zookeeper.Op;
import org.apache.zookeeper.Watcher;
import org.apache.zookeeper.ZooKeeper;
import org.apache.zookeeper.data.Stat;

import static org.apache.zookeeper.CreateMode.PERSISTENT;
import static org.apache.zookeeper.ZooDefs.Ids.OPEN_ACL_UNSAFE;

/** Line protocol for the disposable, isolated ZooKeeper ensemble. */
public final class Journal {
    private static final String HEAD = "/journal";
    private static final String OWNER = "/writer";
    private static final String FENCE = "/fence";
    private static final byte[] EMPTY = new byte[0];

    private static Op create(String path, byte[] bytes) {
        return Op.create(path, bytes, OPEN_ACL_UNSAFE, PERSISTENT);
    }

    // One client, one connection. Cache only confirmed immutable positions.
    // In particular an attempted append needs no preliminary round trip to
    // the leader after a previously fenced read on the same connection.
    private record Head(int count, String pin) {}
    private Head confirmed;
    // Zero is unowned. A connection keeps its original grant even after
    // reading a newer head. Only a separate owner handoff advances it.
    private int generation;

    private boolean acquire(ZooKeeper zk, int previous) throws Exception {
        try {
            generation = zk.setData(OWNER, EMPTY, previous).getVersion();
            return generation == previous + 1;
        } catch (KeeperException.BadVersionException stale) {
            return false;
        }
    }

    private static Head fence(ZooKeeper zk) throws Exception {
        // A successful write fences this client's subsequent reads on a follower.
        zk.setData(FENCE, EMPTY, -1);
        Stat head = new Stat();
        byte[] pin = zk.getData(HEAD, false, head);
        return new Head(head.getVersion(), HexFormat.of().formatHex(pin));
    }

    private static String digest(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static boolean matches(ZooKeeper zk, int position, String pin) throws Exception {
        try {
            byte[] bytes = zk.getData(HEAD + "/" + position, false, null);
            // Position zero stores the initial pin itself. Later positions store whole records.
            return (position == 0 ? HexFormat.of().formatHex(bytes) : digest(bytes)).equals(pin);
        } catch (KeeperException.NoNodeException missing) {
            return false;
        }
    }

    private String read(ZooKeeper zk, int after, String pin) throws Exception {
        Head tip = fence(zk);
        int end = tip.count();
        // A suffix relies on an already verified prefix of immutable children.
        // Even an empty suffix must confirm its boundary on this connection.
        if (after > end || (after > 0 && !matches(zk, after, pin))) return "CONFLICT";
        // END is the commit boundary at the reader. If the connection fails,
        // the reader must discard any records already written to the pipe.
        for (int n = after; n < end; n++) {
            byte[] bytes = zk.getData(HEAD + "/" + (n + 1), false, null);
            System.out.println("EVENT " + Base64.getEncoder().encodeToString(bytes));
        }
        confirmed = tip;
        return "END " + end + " " + tip.pin();
    }

    private String command(ZooKeeper zk, String line) throws Exception {
        if (line.equals("READ")) return read(zk, 0, "-");
        String[] fields = line.split(" ", 5);
        if (fields.length < 3 || fields[2].isEmpty()) return "CONFLICT";
        int expected;
        try {
            expected = Integer.parseInt(fields[1]);
        } catch (NumberFormatException invalid) {
            return "CONFLICT";
        }
        // ZooKeeper reserves version -1 for unconditional writes.
        if (expected < 0 || !Integer.toString(expected).equals(fields[1])) return "CONFLICT";
        if (fields.length == 3 && fields[0].equals("READ") && expected > 0) {
            return read(zk, expected, fields[2]);
        }
        if (fields.length != 5 || !fields[0].equals("APPEND") || expected == Integer.MAX_VALUE) {
            return "CONFLICT";
        }
        if (generation == 0) return "READ_ONLY";
        byte[] bytes;
        try {
            bytes = Base64.getDecoder().decode(fields[4]);
        } catch (IllegalArgumentException invalid) {
            return "CONFLICT";
        }
        if (!digest(bytes).equals(fields[3])) return "CONFLICT";
        // Check the immutable predecessor without requiring an extra write.
        // The conditional transaction below decides whether the head moved.
        if (expected == confirmed.count()) {
            if (!confirmed.pin().equals(fields[2])) return "CONFLICT";
        } else if (!matches(zk, expected, fields[2])) {
            return "CONFLICT";
        }

        int position = expected + 1;
        String path = HEAD + "/" + position;
        try {
            // The head's data version counts transactions, one per immutable child.
            byte[] pin = HexFormat.of().parseHex(fields[3]);
            zk.multi(List.of(Op.check(OWNER, generation), Op.setData(HEAD, pin, expected), create(path, bytes)));
            confirmed = new Head(position, fields[3]);
            return "COMMITTED " + position;
        } catch (KeeperException.BadVersionException | KeeperException.NodeExistsException stale) {
            Head tip = fence(zk);
            if (zk.exists(OWNER, false).getVersion() != generation) return "FENCED";
            if (tip.count() >= position && Arrays.equals(bytes, zk.getData(path, false, null))) {
                return "DUPLICATE " + position;
            }
            return "CONFLICT";
        }
    }

    private static void uncertain() {
        System.out.println("UNCERTAIN");
        System.exit(2);
    }

    public static void main(String[] args) throws Exception {
        System.setProperty("zookeeper.request.timeout", "4000");
        CountDownLatch connected = new CountDownLatch(1);
        AtomicBoolean lost = new AtomicBoolean();
        ZooKeeper zk = new ZooKeeper(args[0], 4000, event -> {
            if (event.getState() == Watcher.Event.KeeperState.SyncConnected) connected.countDown();
            else if (connected.getCount() == 0) lost.set(true);
        });
        try {
            if (!connected.await(8, TimeUnit.SECONDS)) uncertain();
            var journal = new Journal();
            byte[] header = HexFormat.of().parseHex(args[1]);
            if (header.length != 32) throw new IllegalArgumentException("invalid plan digest");
            // The supervisor supplies the generation it is replacing.
            // Never acquire the latest version after a stale handoff, and
            // never use ZooKeeper's wildcard version for a grant or append.
            Integer previous = null;
            if (args.length == 3) {
                previous = Integer.valueOf(args[2]);
                if (previous < 0 || previous == Integer.MAX_VALUE || !previous.toString().equals(args[2])) {
                    throw new IllegalArgumentException("invalid writer generation");
                }
                if (previous == 0) {
                    try {
                        zk.multi(List.of(create(HEAD, header), create(HEAD + "/0", header),
                                         create(FENCE, EMPTY), create(OWNER, EMPTY)));
                    } catch (KeeperException.NodeExistsException existing) {
                        // A delayed first registration must still pass the
                        // header and generation checks below.
                    }
                }
            }
            journal.confirmed = fence(zk);
            if (!matches(zk, 0, args[1])) {
                System.out.println("CONFLICT");
                zk.close();
                return;
            }
            if (previous != null && !journal.acquire(zk, previous)) {
                System.out.println("FENCED");
                zk.close();
                return;
            }
            if (lost.get()) uncertain();
            System.out.println("READY " + journal.generation);
            var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII));
            String line;
            while ((line = input.readLine()) != null && !line.equals("QUIT")) {
                if (lost.get()) uncertain();
                // Never mask a successful write when checking loss of quorum.
                System.out.println(journal.command(zk, line));
            }
        } catch (KeeperException failure) {
            // Closing a session is itself a write. Never wait for it after losing quorum.
            System.err.println(failure.code());
            uncertain();
        }
        zk.close();
    }
}
