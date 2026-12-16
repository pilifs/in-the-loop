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
    private static final String FENCE = "/fence";
    private static final byte[] EMPTY = new byte[0];

    private static Op create(String path, byte[] bytes) {
        return Op.create(path, bytes, OPEN_ACL_UNSAFE, PERSISTENT);
    }

    private static int length(ZooKeeper zk) throws Exception {
        // A successful write fences this client's subsequent reads on a follower.
        zk.setData(FENCE, EMPTY, -1);
        Stat head = new Stat();
        zk.getData(HEAD, false, head);
        return head.getVersion();
    }

    private static String read(ZooKeeper zk) throws Exception {
        int end = length(zk);
        StringBuilder out = new StringBuilder();
        for (int n = 0; n < end; n++) {
            byte[] bytes = zk.getData(HEAD + "/" + (n + 1), false, null);
            out.append("EVENT ").append(Base64.getEncoder().encodeToString(bytes)).append('\n');
        }
        return out.append("END ").append(end).toString();
    }

    private static String append(ZooKeeper zk, String line) throws Exception {
        String[] fields = line.split(" ", 4);
        if (fields.length != 4 || !fields[0].equals("APPEND")) return "CONFLICT";
        int expected;
        byte[] bytes;
        try {
            expected = Integer.parseInt(fields[1]);
            bytes = Base64.getDecoder().decode(fields[3]);
        } catch (IllegalArgumentException invalid) {
            return "CONFLICT";
        }
        // ZooKeeper reserves version -1 for unconditional writes.
        if (expected < 0 || expected == Integer.MAX_VALUE) return "CONFLICT";
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        if (!HexFormat.of().formatHex(digest).equals(fields[2])) return "CONFLICT";

        int position = expected + 1;
        String path = HEAD + "/" + position;
        try {
            // The head's data version counts transactions, one per immutable child.
            zk.multi(List.of(Op.setData(HEAD, EMPTY, expected), create(path, bytes)));
            return "COMMITTED " + position;
        } catch (KeeperException.BadVersionException | KeeperException.NodeExistsException stale) {
            if (length(zk) >= position && Arrays.equals(bytes, zk.getData(path, false, null))) {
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
            try {
                zk.multi(List.of(create(HEAD, EMPTY), create(FENCE, EMPTY)));
            } catch (KeeperException.NodeExistsException existing) {
                length(zk);
            }
            if (lost.get()) uncertain();
            System.out.println("READY");
            var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII));
            String line;
            while ((line = input.readLine()) != null && !line.equals("QUIT")) {
                if (lost.get()) uncertain();
                // Never mask a successful write when checking loss of quorum.
                System.out.println(line.equals("READ") ? read(zk) : append(zk, line));
            }
        } catch (KeeperException failure) {
            // Closing a session is itself a write. Never wait for it after losing quorum.
            System.err.println(failure.code());
            uncertain();
        }
        zk.close();
    }
}
