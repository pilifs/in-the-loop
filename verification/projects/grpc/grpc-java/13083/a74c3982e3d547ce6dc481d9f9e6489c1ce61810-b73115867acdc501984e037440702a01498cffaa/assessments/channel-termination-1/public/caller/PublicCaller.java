import com.google.common.util.concurrent.ListenableFuture;
import com.google.common.util.concurrent.SettableFuture;
import io.grpc.Attributes;
import io.grpc.CallOptions;
import io.grpc.ChannelCredentials;
import io.grpc.ChannelLogger;
import io.grpc.ClientCall;
import io.grpc.ClientStreamTracer;
import io.grpc.InternalChannelz;
import io.grpc.InternalLogId;
import io.grpc.ManagedChannel;
import io.grpc.Metadata;
import io.grpc.MethodDescriptor;
import io.grpc.Status;
import io.grpc.internal.ClientStream;
import io.grpc.internal.ClientTransportFactory;
import io.grpc.internal.ConnectionClientTransport;
import io.grpc.internal.ManagedChannelImplBuilder;
import io.grpc.internal.SimpleDisconnectError;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.lang.reflect.Field;
import java.net.SocketAddress;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/**
 * One bounded channel history on the production channel of grpc-core: newCall, start, cancel, shutdown,
 * awaitTermination, shutdownNow. The channel is ManagedChannelImpl with its own stream registry, its direct-address
 * resolution and its default pick-first policy. grpc-core ships no transport, so the caller supplies one that is
 * connecting for the whole history and honours shutdown: no stream ever reaches it.
 *
 * "early" holds the monitor of the channel's stream registry while another thread runs ClientCall.start, waits until
 * that thread is blocked on that monitor inside RetriableStream.start, and completes ClientCall.cancel before it
 * lets go. "ordinary" holds and lets go the same way and cancels after start has returned. "unheld" holds nothing.
 * Termination is read from the channel (isTerminated, awaitTermination), from the transport (was it shut down) and
 * from the transport factory (was it closed), apart from what the registry holds and what the listener was told.
 */
public class PublicCaller {
    static final long DEADLINE_SECONDS = 2;
    static final List<String> EVENTS = Collections.synchronizedList(new ArrayList<>());

    static void log(String event) {
        EVENTS.add(event);
    }

    static final class Endpoint extends SocketAddress {
        @Override public String toString() {
            return "connecting-endpoint";
        }
    }

    /** A connection that is still being made when the history ends, and that ends when it is told to. */
    static final class ConnectingTransport implements ConnectionClientTransport {
        final InternalLogId id = InternalLogId.allocate("ConnectingTransport", null);
        volatile Listener listener;
        volatile boolean shutDown;
        volatile int streams;

        @Override public Runnable start(Listener listener) {
            this.listener = listener;
            return null;
        }

        @Override public void shutdown(Status reason) {
            if (shutDown) {
                return;
            }
            shutDown = true;
            listener.transportShutdown(reason, SimpleDisconnectError.SUBCHANNEL_SHUTDOWN);
            listener.transportTerminated();
        }

        @Override public void shutdownNow(Status reason) {
            shutdown(reason);
        }

        @Override public ClientStream newStream(MethodDescriptor<?, ?> method, Metadata headers, CallOptions options,
                ClientStreamTracer[] tracers) {
            streams++;
            throw new IllegalStateException("this transport never became ready");
        }

        @Override public void ping(PingCallback callback, Executor executor) {
            throw new UnsupportedOperationException();
        }

        @Override public Attributes getAttributes() {
            return Attributes.EMPTY;
        }

        @Override public InternalLogId getLogId() {
            return id;
        }

        @Override public ListenableFuture<InternalChannelz.SocketStats> getStats() {
            return SettableFuture.create();
        }
    }

    static final class Transports implements ClientTransportFactory {
        final ScheduledExecutorService timers = Executors.newSingleThreadScheduledExecutor(task -> {
            Thread thread = new Thread(task, "timers");
            thread.setDaemon(true);
            return thread;
        });
        final List<ConnectingTransport> made = new CopyOnWriteArrayList<>();
        volatile boolean closed;

        @Override public ConnectionClientTransport newClientTransport(SocketAddress address, ClientTransportOptions options,
                ChannelLogger logger) {
            ConnectingTransport transport = new ConnectingTransport();
            made.add(transport);
            return transport;
        }

        @Override public ScheduledExecutorService getScheduledExecutorService() {
            return timers;
        }

        @Override public SwapChannelCredentialsResult swapChannelCredentials(ChannelCredentials credentials) {
            return null;
        }

        @Override public void close() {
            closed = true;
        }

        @Override public Collection<Class<? extends SocketAddress>> getSupportedSocketAddressTypes() {
            return Collections.singleton(Endpoint.class);
        }

        String state() {
            boolean down = !made.isEmpty();
            int streams = 0;
            for (ConnectingTransport transport : made) {
                down &= transport.shutDown;
                streams += transport.streams;
            }
            return "transports=" + made.size() + " streams=" + streams + " transportShutDown=" + down + " factoryClosed=" + closed;
        }
    }

    static final MethodDescriptor.Marshaller<byte[]> BYTES = new MethodDescriptor.Marshaller<byte[]>() {
        @Override public InputStream stream(byte[] value) {
            return new ByteArrayInputStream(value);
        }

        @Override public byte[] parse(InputStream stream) {
            try {
                return stream.readAllBytes();
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
    };

    static Object read(Object target, Class<?> owner, String name) throws ReflectiveOperationException {
        Field field = owner.getDeclaredField(name);
        field.setAccessible(true);
        return field.get(target);
    }

    static String top(Throwable thrown) {
        StackTraceElement[] frames = thrown.getStackTrace();
        return frames.length == 0 ? "no frame" : frames[0].getClassName() + "." + frames[0].getMethodName();
    }

    /** Where THREAD stands once it is blocked on GATE, which this thread owns. */
    static String held(Thread thread, Object gate) throws InterruptedException {
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        while (System.nanoTime() < end) {
            ThreadInfo info = threads.getThreadInfo(thread.getId(), 24);
            if (info != null && info.getThreadState() == Thread.State.BLOCKED && info.getLockInfo() != null
                    && info.getLockInfo().getIdentityHashCode() == System.identityHashCode(gate)
                    && info.getLockOwnerId() == Thread.currentThread().getId() && info.getStackTrace().length > 0) {
                StackTraceElement[] frames = info.getStackTrace();
                boolean starting = false;
                for (StackTraceElement frame : frames) {
                    starting |= frame.getClassName().equals("io.grpc.internal.RetriableStream")
                            && frame.getMethodName().equals("start");
                }
                return frames[0].getClassName() + "." + frames[0].getMethodName()
                        + (starting ? " inside RetriableStream.start" : " outside RetriableStream.start");
            }
            if (!thread.isAlive()) {
                throw new IllegalStateException("start ended before it reached the registry");
            }
            Thread.sleep(1);
        }
        throw new IllegalStateException("start did not reach the registry within 10 s");
    }

    static void cancel(ClientCall<?, ?> call) {
        try {
            call.cancel("cancelled by the caller", null);
            log("cancel returned");
        } catch (Throwable thrown) {
            log("cancel threw " + thrown.getClass().getName() + " at " + top(thrown));
        }
    }

    public static String observe(String[] args) throws Exception {
        String history = args[0];
        if (!history.equals("early") && !history.equals("ordinary") && !history.equals("unheld")) {
            throw new IllegalArgumentException(history);
        }
        Transports transports = new Transports();
        ManagedChannel channel = new ManagedChannelImplBuilder(new Endpoint(), "termination.check", () -> transports,
                (ManagedChannelImplBuilder.ChannelBuilderDefaultPortProvider) null).directExecutor().build();
        Object impl = read(channel, Class.forName("io.grpc.internal.ForwardingManagedChannel"), "delegate");
        Object registry = read(impl, impl.getClass(), "uncommittedRetriableStreamsRegistry");
        Object gate = read(registry, registry.getClass(), "lock");

        MethodDescriptor<byte[], byte[]> method = MethodDescriptor.<byte[], byte[]>newBuilder()
                .setType(MethodDescriptor.MethodType.UNARY).setFullMethodName("termination.Check/Call")
                .setRequestMarshaller(BYTES).setResponseMarshaller(BYTES).build();
        ClientCall<byte[], byte[]> call = channel.newCall(method, CallOptions.DEFAULT);
        log("channel=" + impl.getClass().getName() + " call=" + call.getClass().getName() + " state=" + channel.getState(false)
                + " " + transports.state() + " registered=" + registered(registry, gate));

        ClientCall.Listener<byte[]> listener = new ClientCall.Listener<byte[]>() {
            @Override public void onHeaders(Metadata headers) {
                log("listener.onHeaders on " + Thread.currentThread().getName());
            }

            @Override public void onMessage(byte[] message) {
                log("listener.onMessage on " + Thread.currentThread().getName());
            }

            @Override public void onReady() {
                log("listener.onReady on " + Thread.currentThread().getName());
            }

            @Override public void onClose(Status status, Metadata trailers) {
                log("listener.onClose " + status.getCode() + " \"" + status.getDescription() + "\" on "
                        + Thread.currentThread().getName());
            }
        };
        Thread starter = new Thread(() -> {
            try {
                call.start(listener, new Metadata());
                log("start returned");
            } catch (Throwable thrown) {
                log("start threw " + thrown.getClass().getName() + " at " + top(thrown));
            }
        }, "starter");

        if (history.equals("unheld")) {
            starter.start();
        } else {
            synchronized (gate) {
                starter.start();
                log("start held at " + held(starter, gate));
                if (history.equals("early")) {
                    cancel(call);
                    log("registered=" + registered(registry, gate));
                }
                log("hold released");
            }
        }
        starter.join(TimeUnit.SECONDS.toMillis(10));
        if (starter.isAlive()) {
            throw new IllegalStateException("start did not end within 10 s of the release");
        }
        log("registered=" + registered(registry, gate));
        if (!history.equals("early")) {
            cancel(call);
            log("registered=" + registered(registry, gate));
        }

        channel.shutdown();
        log("shutdown returned: isShutdown=" + channel.isShutdown() + " isTerminated=" + channel.isTerminated()
                + " state=" + channel.getState(false));
        log("awaitTermination(" + DEADLINE_SECONDS + "s)=" + channel.awaitTermination(DEADLINE_SECONDS, TimeUnit.SECONDS)
                + " " + transports.state() + " registered=" + registered(registry, gate));

        channel.shutdownNow();
        log("shutdownNow returned: isTerminated=" + channel.isTerminated());
        log("awaitTermination(" + DEADLINE_SECONDS + "s)=" + channel.awaitTermination(DEADLINE_SECONDS, TimeUnit.SECONDS)
                + " " + transports.state() + " registered=" + registered(registry, gate));
        synchronized (EVENTS) {
            return String.join("; ", EVENTS);
        }
    }

    static int registered(Object registry, Object gate) throws ReflectiveOperationException {
        synchronized (gate) {
            return ((Collection<?>) read(registry, registry.getClass(), "uncommittedRetriableStreams")).size();
        }
    }
}
