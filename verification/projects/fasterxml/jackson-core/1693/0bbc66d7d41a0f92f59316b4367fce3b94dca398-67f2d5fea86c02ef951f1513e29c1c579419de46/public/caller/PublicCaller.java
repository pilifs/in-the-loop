import java.io.ByteArrayInputStream;
import java.io.DataInput;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.StringJoiner;
import java.util.function.Supplier;

import tools.jackson.core.*;
import tools.jackson.core.base.BinaryTSFactory;
import tools.jackson.core.base.DecorableTSFactory;
import tools.jackson.core.io.IOContext;
import tools.jackson.core.io.InputDecorator;
import tools.jackson.core.json.JsonFactory;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.JsonRecyclerPools;
import tools.jackson.core.util.RecyclerPool;

public class PublicCaller {
    private static byte[] document() {
        return "[\"x\"]".getBytes(StandardCharsets.UTF_8);
    }

    private static final class Trial {
        final IllegalStateException primary = new IllegalStateException("construction");
        final IOException closeFailure = new IOException("close");
        final IllegalStateException releaseFailure = new IllegalStateException("release");
        final AssertionError assertion = new AssertionError("read");
        final List<String> events = new ArrayList<>();

        String label(Throwable t) {
            if (t == primary) return "E";
            if (t == closeFailure) return "C";
            if (t == releaseFailure) return "R";
            if (t == assertion) return "A";
            return t.getClass().getName();
        }

        String describe(Throwable t) {
            if (t == null) return "returnedParser";
            StringJoiner suppressed = new StringJoiner(",", "[", "]");
            for (Throwable secondary : t.getSuppressed()) suppressed.add(label(secondary));
            return label(t) + suppressed;
        }

        void recordCatch(Throwable t) {
            events.add(t == null ? "returnedParser" : "catch(" + describe(t) + ")");
        }
    }

    // Observe only the call to createParser. An unexpected successful parser is cleaned up separately.
    private static Throwable construct(Supplier<JsonParser> call) {
        JsonParser parser;
        try {
            parser = call.get();
        } catch (RuntimeException | AssertionError t) {
            return t;
        }
        parser.close();
        return null;
    }

    private static abstract class Decorator extends InputDecorator {
        @Override public InputStream decorate(IOContext c, InputStream in) {
            throw new UnsupportedOperationException("unexpected stream decoration");
        }
        @Override public InputStream decorate(IOContext c, byte[] bytes, int off, int len) {
            throw new UnsupportedOperationException("unexpected byte-array decoration");
        }
        @Override public Reader decorate(IOContext c, Reader reader) {
            throw new UnsupportedOperationException("unexpected reader decoration");
        }
    }

    private static final class RejectInput extends Decorator {
        final List<InputStream> handles = new ArrayList<>();
        Trial trial;

        void begin() {
            handles.clear();
            trial = new Trial();
        }

        @Override public InputStream decorate(IOContext c, InputStream in) {
            handles.add(in);
            throw trial.primary;
        }
    }

    // InputStream.read() reports EOF as -1. Only IOException produces this separate observation.
    private static final int IO_FAILURE = -2;
    private static final int NO_HANDLE = -3;

    private static int probe(InputStream in) {
        if (in == null) return NO_HANDLE;
        try {
            return in.read();
        } catch (IOException closed) {
            return IO_FAILURE;
        }
    }

    private static String showRead(int value) {
        if (value == IO_FAILURE) return "closed";
        if (value == NO_HANDLE) return "noHandle";
        return Integer.toString(value);
    }

    private record Owned(boolean file, Trial trial, Throwable caught, int callbacks, int read) {
        String describe() {
            return (file ? "File" : "Path") + "(decorations=" + callbacks + ","
                    + trial.describe(caught) + "," + showRead(read) + ")";
        }
    }

    private static Owned owned(JsonFactory factory, ObjectReadContext ctx, RejectInput decorator,
                               Path path, boolean file) throws IOException {
        decorator.begin();
        try {
            Throwable caught = construct(() -> file ? factory.createParser(ctx, path.toFile())
                                                    : factory.createParser(ctx, path));
            List<InputStream> handles = decorator.handles;
            int read = probe(handles.isEmpty() ? null : handles.get(0));
            return new Owned(file, decorator.trial, caught, handles.size(), read);
        } finally {
            for (InputStream in : decorator.handles) in.close();
        }
    }

    private static String ownedPair(boolean fileFirst) throws IOException {
        RejectInput decorator = new RejectInput();
        JsonFactory factory = JsonFactory.builder().inputDecorator(decorator).build();
        ObjectReadContext ctx = ObjectReadContext.empty();
        Path path = Files.createTempFile("jackson-1693-", ".json");
        try {
            Files.write(path, document());
            Owned first = owned(factory, ctx, decorator, path, fileFirst);
            Owned second = owned(factory, ctx, decorator, path, !fileFirst);
            return first.describe() + "," + second.describe();
        } finally {
            Files.delete(path);
        }
    }

    private static String borrowed() throws IOException {
        class BorrowedStream extends ByteArrayInputStream {
            int closes;
            BorrowedStream() { super(document()); }
            @Override public void close() throws IOException { closes++; super.close(); }
        }
        RejectInput decorator = new RejectInput();
        JsonFactory factory = JsonFactory.builder().inputDecorator(decorator).build();
        decorator.begin();
        try (BorrowedStream stream = new BorrowedStream()) {
            Throwable caught = construct(() -> factory.createParser(ObjectReadContext.empty(), stream));
            boolean same = decorator.handles.size() == 1 && decorator.handles.get(0) == stream;
            return "decorations=" + decorator.handles.size() + (same ? ",sameInput," : ",differentInput,")
                    + "catch(" + decorator.trial.describe(caught) + "),close=" + stream.closes
                    + ",read=" + showRead(probe(stream));
        }
    }

    private static String successfulArray() {
        RecyclerPool<BufferRecycler> pool = JsonRecyclerPools.newBoundedPool(1);
        JsonFactory factory = JsonFactory.builder().recyclerPool(pool).build();
        List<String> trace = new ArrayList<>();
        trace.add("pool=" + pool.pooledCount());
        try (JsonParser parser = factory.createParser(ObjectReadContext.empty(), document())) {
            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                trace.add(token == JsonToken.VALUE_STRING ? token.name() + "(" + parser.getString() + ")"
                                                         : token.name());
            }
            trace.add("null");
        }
        trace.add("close=ok");
        trace.add("pool=" + pool.pooledCount());
        return String.join(",", trace);
    }

    private enum Read { SUCCEED, THROW_PRIMARY, THROW_ASSERTION }
    private enum Close { SUCCEED, THROW_IO, THROW_PRIMARY }

    private static final class TrackedStream extends FilterInputStream {
        final Trial trial;
        final Read onRead;
        final Close onClose;
        final boolean fileWrapper;
        int reads;
        int closes;

        TrackedStream(InputStream in, Trial trial, Read onRead, Close onClose, boolean fileWrapper) {
            super(in);
            this.trial = trial;
            this.onRead = onRead;
            this.onClose = onClose;
            this.fileWrapper = fileWrapper;
        }

        void recordRead(boolean bulk) {
            trial.events.add(fileWrapper && !bulk ? "singleByteRead" : "read");
            if (++reads == 1) {
                if (onRead == Read.THROW_PRIMARY) throw trial.primary;
                if (onRead == Read.THROW_ASSERTION) throw trial.assertion;
            }
        }

        @Override public int read() throws IOException {
            recordRead(false);
            return in.read();
        }
        @Override public int read(byte[] dst, int off, int len) throws IOException {
            recordRead(true);
            return in.read(dst, off, len);
        }
        @Override public void close() throws IOException {
            closes++;
            trial.events.add(fileWrapper ? "closeWrapper" : "close");
            if (onClose == Close.THROW_IO) throw trial.closeFailure;
            if (onClose == Close.THROW_PRIMARY) throw trial.primary;
            in.close();
        }
    }

    private static final class FromBytes extends Decorator {
        final Trial trial;
        final Read read;
        final Close close;
        TrackedStream stream;

        FromBytes(Trial trial, Read read, Close close) {
            this.trial = trial;
            this.read = read;
            this.close = close;
        }
        @Override public InputStream decorate(IOContext c, byte[] bytes, int off, int len) {
            trial.events.add("decorate");
            stream = new TrackedStream(new ByteArrayInputStream(bytes, off, len), trial, read, close, false);
            return stream;
        }
    }

    private static RecyclerPool<BufferRecycler> recordingPool(Trial trial, boolean throwOnRelease) {
        return new RecyclerPool<>() {
            private BufferRecycler acquired;
            @Override public BufferRecycler acquirePooled() {
                acquired = new BufferRecycler();
                return acquired;
            }
            @Override public void releasePooled(BufferRecycler recycler) {
                trial.events.add(recycler == acquired ? "release" : "releaseDifferentRecycler");
                if (throwOnRelease) throw trial.releaseFailure;
            }
        };
    }

    private static Throwable fromBytes(FromBytes decorator, RecyclerPool<BufferRecycler> pool) {
        JsonFactory factory = JsonFactory.builder().inputDecorator(decorator).recyclerPool(pool).build();
        return construct(() -> factory.createParser(ObjectReadContext.empty(), document()));
    }

    private static String distinctFailures() {
        Trial trial = new Trial();
        FromBytes decorator = new FromBytes(trial, Read.THROW_PRIMARY, Close.THROW_IO);
        trial.recordCatch(fromBytes(decorator, recordingPool(trial, true)));
        return String.join(",", trial.events);
    }

    // Only the backend callback is provided here. BinaryTSFactory owns the public overload and cleanup.
    private static final class BinaryBuilder extends DecorableTSFactory.DecorableTSFBuilder<RejectBinary, BinaryBuilder> {
        final FromBytes decorator;
        BinaryBuilder(FromBytes decorator) {
            super(StreamReadConstraints.defaults(), StreamWriteConstraints.defaults(),
                    ErrorReportConfiguration.defaults(), 0, 0);
            this.decorator = decorator;
            inputDecorator(decorator);
            recyclerPool(recordingPool(decorator.trial, false));
        }
        @Override public RejectBinary build() { return new RejectBinary(this); }
    }

    private static final class RejectBinary extends BinaryTSFactory {
        final FromBytes decorator;
        RejectBinary(BinaryBuilder builder) { super(builder); decorator = builder.decorator; }
        @Override protected JsonParser _createParser(ObjectReadContext c, IOContext io, InputStream in) {
            decorator.trial.events.add(in == decorator.stream ? "backend(sameStream)" : "backend(differentStream)");
            throw decorator.trial.primary;
        }
        @Override protected JsonParser _createParser(ObjectReadContext c, IOContext io, byte[] b, int off, int len) {
            throw new UnsupportedOperationException("byte-array backend");
        }
        @Override protected JsonParser _createParser(ObjectReadContext c, IOContext io, DataInput input) {
            throw new UnsupportedOperationException("DataInput backend");
        }
        @Override protected JsonGenerator _createGenerator(ObjectWriteContext c, IOContext io, OutputStream out) {
            throw new UnsupportedOperationException();
        }
        @Override public TokenStreamFactory copy() { return this; }
        @Override public TokenStreamFactory snapshot() { return this; }
        @Override public TSFBuilder<?, ?> rebuild() { throw new UnsupportedOperationException(); }
        @Override public boolean canParseAsync() { return false; }
        @Override public boolean canUseSchema(FormatSchema schema) { return false; }
        @Override public String getFormatName() { return "caller-binary"; }
        @Override public Version version() { return Version.unknownVersion(); }
    }

    private static String binary() {
        Trial trial = new Trial();
        FromBytes decorator = new FromBytes(trial, Read.SUCCEED, Close.SUCCEED);
        RejectBinary factory = new BinaryBuilder(decorator).build();
        trial.recordCatch(construct(() -> factory.createParser(ObjectReadContext.empty(), document())));
        return String.join(",", trial.events);
    }

    private static String caughtType(Throwable t) {
        if (t == null) return "returnedParser";
        return t.getClass() == IllegalArgumentException.class ? "IllegalArgumentException" : t.getClass().getName();
    }

    private static String sameFailure(boolean inspectBoundedPool) {
        Trial trial = new Trial();
        FromBytes decorator = new FromBytes(trial, Read.THROW_PRIMARY, Close.THROW_PRIMARY);
        RecyclerPool<BufferRecycler> pool = inspectBoundedPool ? JsonRecyclerPools.newBoundedPool(1)
                                                              : recordingPool(trial, false);
        int initial = pool.pooledCount();
        Throwable caught = fromBytes(decorator, pool);
        if (decorator.stream == null) return "no decorated stream";
        int reads = decorator.stream.reads;
        int closes = decorator.stream.closes;
        if (inspectBoundedPool) {
            if (reads != 1) return "read=" + reads;
            return "pool=" + initial + ",close=" + closes + ",catch=" + caughtType(caught) + ",pool=" + pool.pooledCount();
        }
        return "read=" + reads + ",close=" + closes + ",catch=" + caughtType(caught)
                + (caught == trial.primary ? "==E," : "!=E,") + trial.describe(trial.primary);
    }

    private static String wrapperFailure() throws IOException {
        Trial trial = new Trial();
        class FileDecorator extends Decorator {
            InputStream raw;
            @Override public InputStream decorate(IOContext c, InputStream in) {
                trial.events.add("decorate");
                raw = in;
                return new TrackedStream(in, trial, Read.THROW_PRIMARY, Close.THROW_IO, true);
            }
        }
        FileDecorator decorator = new FileDecorator();
        JsonFactory factory = JsonFactory.builder().inputDecorator(decorator).build();
        Path path = Files.createTempFile("jackson-1693-", ".json");
        try {
            Files.write(path, document());
            try {
                trial.recordCatch(construct(() -> factory.createParser(ObjectReadContext.empty(), path.toFile())));
                trial.events.add("raw=" + showRead(probe(decorator.raw)));
                return String.join(",", trial.events);
            } finally {
                if (decorator.raw != null) decorator.raw.close();
            }
        } finally {
            Files.delete(path);
        }
    }

    private static String assertionFailure() {
        Trial trial = new Trial();
        FromBytes decorator = new FromBytes(trial, Read.THROW_ASSERTION, Close.SUCCEED);
        RecyclerPool<BufferRecycler> pool = JsonRecyclerPools.newBoundedPool(1);
        if (pool.pooledCount() != 0) return "pool initially nonempty";
        Throwable caught = fromBytes(decorator, pool);
        trial.events.add(caught == null ? "returnedParser" : "catch(" + trial.label(caught) + ")");
        if (decorator.stream == null) return "no decorated stream";
        return String.join(",", trial.events) + ",close=" + decorator.stream.closes + ",pool=" + pool.pooledCount();
    }

    public static String observe(String[] args) throws IOException {
        return switch (args[0]) {
            case "q1" -> ownedPair(true);
            case "q2" -> ownedPair(false);
            case "q3" -> borrowed();
            case "q4" -> successfulArray();
            case "q5" -> distinctFailures();
            case "q6" -> binary();
            case "q7" -> sameFailure(false);
            case "q8" -> sameFailure(true);
            case "q9" -> wrapperFailure();
            case "q10" -> assertionFailure();
            default -> throw new IllegalArgumentException("unknown question");
        };
    }

    public static boolean closesOwnedInput(int overload, int firstByte) throws IOException {
        Path path = Files.createTempFile("jackson-1693-", ".json");
        try {
            byte[] bytes = document();
            bytes[0] = (byte) firstByte;
            Files.write(path, bytes);
            RejectInput decorator = new RejectInput();
            JsonFactory factory = JsonFactory.builder().inputDecorator(decorator).build();
            Owned result = owned(factory, ObjectReadContext.empty(), decorator, path, overload == 0);
            return result.callbacks == 1 && result.caught == result.trial.primary
                    && result.caught.getSuppressed().length == 0 && result.read == IO_FAILURE;
        } finally {
            Files.delete(path);
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println(closesOwnedInput(Integer.parseInt(args[0]), Integer.parseInt(args[1])));
    }
}
