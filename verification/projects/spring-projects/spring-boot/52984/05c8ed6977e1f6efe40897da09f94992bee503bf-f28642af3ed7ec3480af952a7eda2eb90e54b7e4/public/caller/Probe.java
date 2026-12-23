import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import io.grpc.CallOptions;
import io.grpc.Channel;
import io.grpc.ManagedChannel;
import io.grpc.MethodDescriptor;
import io.grpc.Server;
import io.grpc.ServerServiceDefinition;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.stub.ClientCalls;
import io.grpc.stub.ServerCalls;

/**
 * One unary method over plain bytes, shared by the V01 and V02 callers for the added rows that make a call. The answer
 * names the server that gave it and the number of bytes it received. gRPC alone is used, and no class of Boot or Spring.
 */
public final class Probe {
    private Probe() {
    }

    private static final class Bytes implements MethodDescriptor.Marshaller<byte[]> {

        @Override
        public InputStream stream(byte[] value) {
            return new ByteArrayInputStream(value);
        }

        @Override
        public byte[] parse(InputStream stream) {
            try {
                return stream.readAllBytes();
            }
            catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }

    }

    static final MethodDescriptor<byte[], byte[]> CALL = MethodDescriptor.<byte[], byte[]>newBuilder()
        .setType(MethodDescriptor.MethodType.UNARY)
        .setFullMethodName("probe/Call")
        .setRequestMarshaller(new Bytes())
        .setResponseMarshaller(new Bytes())
        .build();

    /** The service of the server called NAME. */
    static ServerServiceDefinition service(String name) {
        return ServerServiceDefinition.builder("probe").addMethod(CALL, ServerCalls.asyncUnaryCall((request, answers) -> {
            answers.onNext((name + " after " + request.length + " byte(s)").getBytes(StandardCharsets.UTF_8));
            answers.onCompleted();
        })).build();
    }

    /** One call with SIZE bytes: who answered, or the status it ended with. */
    static String call(Channel channel, int size) {
        try {
            byte[] answer = ClientCalls.blockingUnaryCall(channel, CALL, CallOptions.DEFAULT.withDeadlineAfter(15, TimeUnit.SECONDS), new byte[size]);
            return "answered by " + new String(answer, StandardCharsets.UTF_8);
        }
        catch (StatusRuntimeException ex) {
            // The text of UNAVAILABLE says how far a connection got before it was lost, which differs from run to run.
            return "ended with " + ex.getStatus().getCode()
                    + ((ex.getStatus().getCode() == Status.Code.UNAVAILABLE) ? "" : ": " + ex.getStatus().getDescription());
        }
    }

    /** Closes a channel. The text is empty unless the channel is still alive afterwards, so a leak shows in the answer. */
    static String close(ManagedChannel channel) throws InterruptedException {
        return channel.shutdownNow().awaitTermination(10, TimeUnit.SECONDS) ? "" : "; the channel did not terminate in cleanup";
    }

    /** Closes a server in the same way. */
    static String close(Server server) throws InterruptedException {
        return server.shutdownNow().awaitTermination(10, TimeUnit.SECONDS) ? "" : "; the server did not terminate in cleanup";
    }
}
