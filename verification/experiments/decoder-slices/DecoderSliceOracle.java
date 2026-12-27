import java.io.BufferedOutputStream;
import java.io.DataOutputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;

/**
 * Physical-JVM reference oracle and shared bytecode subject for Q207 ({@code java/decoder-slices}).
 *
 * <p>Both the live OpenJDK reference execution and {@code jvmcontract}'s symbolic {@code Engine}
 * execute the exact same {@code slice2*} and {@code slice4Utf8} methods compiled into
 * {@code DecoderSliceOracle.class}, verified at runtime via {@code Class.getResourceAsStream}.
 * Platform default charset constructors are intentionally excluded.
 *
 * <p>In {@code exhaustive2}, each of the {@code 1,179,648} invocations binds its actual call-site
 * arguments {@code (charsetIdx, b0, b1, off, len)} to a verified unique global ordinal in a
 * {@code 1,179,648}-slot call-site multiplicity table AND writes an 8-byte bound record
 * {@code [packedCsSlice, b0, b1, utf16Len, u0Hi, u0Lo, u1Hi, u1Lo]} so a duplicated input replacing
 * another with identical decoded units cannot slip through either live generation or offline replay.
 */
public final class DecoderSliceOracle {
    public static final int RECORD_STRIDE_BYTES = 8;

    private static final int[][] LEGAL_2BYTE_SLICES = {
        {0, 0}, {0, 1}, {0, 2}, {1, 0}, {1, 1}, {2, 0}
    };

    private static final int[][] ILLEGAL_2BYTE_SLICES = {
        {-1, 0}, {0, -1}, {0, 3}, {1, 2}, {2, 1}, {3, 0},
        {Integer.MIN_VALUE, 0}, {0, Integer.MAX_VALUE}, {2, Integer.MAX_VALUE}
    };

    private DecoderSliceOracle() {}

    public static String slice2Utf8(byte b0, byte b1, int off, int len) {
        byte[] buf = new byte[] {b0, b1};
        return new String(buf, off, len, StandardCharsets.UTF_8);
    }

    public static String slice2UsAscii(byte b0, byte b1, int off, int len) {
        byte[] buf = new byte[] {b0, b1};
        return new String(buf, off, len, StandardCharsets.US_ASCII);
    }

    public static String slice2Iso88591(byte b0, byte b1, int off, int len) {
        byte[] buf = new byte[] {b0, b1};
        return new String(buf, off, len, StandardCharsets.ISO_8859_1);
    }

    public static String slice2Utf16(byte b0, byte b1, int off, int len) {
        byte[] buf = new byte[] {b0, b1};
        return new String(buf, off, len, StandardCharsets.UTF_16);
    }

    public static String slice4Utf8(byte b0, byte b1, byte b2, byte b3, int off, int len) {
        byte[] buf = new byte[] {b0, b1, b2, b3};
        return new String(buf, off, len, StandardCharsets.UTF_8);
    }

    private static int legalSliceOrdinal(int off, int len) {
        for (int i = 0; i < LEGAL_2BYTE_SLICES.length; i++) {
            if (LEGAL_2BYTE_SLICES[i][0] == off && LEGAL_2BYTE_SLICES[i][1] == len) {
                return i;
            }
        }
        throw new IllegalArgumentException("illegal 2-byte slice (" + off + ", " + len + ")");
    }

    private static String callSlice2Raw(int charsetIdx, byte b0, byte b1, int off, int len) {
        return switch (charsetIdx) {
            case 0 -> slice2Utf8(b0, b1, off, len);
            case 1 -> slice2UsAscii(b0, b1, off, len);
            case 2 -> slice2Iso88591(b0, b1, off, len);
            default -> throw new IllegalArgumentException("bad charsetIdx " + charsetIdx);
        };
    }

    private static void invokeAndWriteBoundRecord(
            byte[] callMultiplicity,
            long expectedGlobalOrdinal,
            int charsetIdx,
            byte actualB0,
            byte actualB1,
            int actualOff,
            int actualLen,
            DataOutputStream out) throws Exception {
        int ub0 = actualB0 & 0xFF;
        int ub1 = actualB1 & 0xFF;
        int sliceOrd = legalSliceOrdinal(actualOff, actualLen);
        if (charsetIdx < 0 || charsetIdx >= 3) {
            throw new IllegalArgumentException("invalid charsetIdx " + charsetIdx);
        }
        long actualOrdinal = (charsetIdx * 393216L) + (((long) ((ub0 << 8) | ub1)) * 6L) + sliceOrd;
        if (actualOrdinal != expectedGlobalOrdinal) {
            throw new IllegalStateException(
                "call-point argument ordinal mismatch: expected " + expectedGlobalOrdinal + " got " + actualOrdinal);
        }
        int idx = (int) actualOrdinal;
        if (callMultiplicity[idx] != 0) {
            throw new IllegalStateException("duplicate call-point argument ordinal " + actualOrdinal);
        }
        callMultiplicity[idx] = 1;

        String s = callSlice2Raw(charsetIdx, actualB0, actualB1, actualOff, actualLen);
        int slen = s.length();
        if (slen < 0 || slen > 2) {
            throw new IllegalStateException("unexpected decoded length " + slen);
        }
        int u0 = (slen >= 1) ? (int) s.charAt(0) : 0;
        int u1 = (slen >= 2) ? (int) s.charAt(1) : 0;
        int packedCsSlice = ((charsetIdx & 0x0F) << 4) | (sliceOrd & 0x0F);

        out.writeByte(packedCsSlice);
        out.writeByte(ub0);
        out.writeByte(ub1);
        out.writeByte(slen);
        out.writeShort(u0);
        out.writeShort(u1);
    }

    private static String loadedClassSha256() throws Exception {
        try (InputStream in = DecoderSliceOracle.class.getResourceAsStream("DecoderSliceOracle.class")) {
            if (in == null) {
                throw new IllegalStateException("DecoderSliceOracle.class resource stream unavailable");
            }
            byte[] bytes = in.readAllBytes();
            if (bytes.length == 0) {
                throw new IllegalStateException("empty DecoderSliceOracle.class bytes");
            }
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(bytes);
            StringBuilder sb = new StringBuilder(64);
            for (byte b : digest) {
                sb.append(String.format("%02x", b & 0xff));
            }
            return sb.toString();
        }
    }

    private static String jsonEscape(String s) {
        if (s == null) {
            return "";
        }
        return s.replace("\\", "\\\\").replace("\"", "\\\"");
    }

    private static void runExhaustive2(Path outBin, Path outMetaJson) throws Exception {
        String clsSha = loadedClassSha256();
        String[] charsetNames = {"UTF_8", "US_ASCII", "ISO_8859_1"};
        byte[] callMultiplicity = new byte[1179648];
        long totalRecords = 0L;
        long[] perCharsetCounts = new long[3];

        try (DataOutputStream out = new DataOutputStream(
                new BufferedOutputStream(new FileOutputStream(outBin.toFile()), 1 << 20))) {
            for (int ci = 0; ci < 3; ci++) {
                long csCount = 0L;
                for (int b0 = 0; b0 < 256; b0++) {
                    byte bb0 = (byte) b0;
                    for (int b1 = 0; b1 < 256; b1++) {
                        byte bb1 = (byte) b1;
                        for (int si = 0; si < LEGAL_2BYTE_SLICES.length; si++) {
                            int off = LEGAL_2BYTE_SLICES[si][0];
                            int len = LEGAL_2BYTE_SLICES[si][1];
                            invokeAndWriteBoundRecord(
                                callMultiplicity, totalRecords, ci, bb0, bb1, off, len, out);
                            csCount++;
                            totalRecords++;
                        }
                    }
                }
                if (csCount != 393216L) {
                    throw new IllegalStateException("expected 393216 records for " + charsetNames[ci] + ", got " + csCount);
                }
                perCharsetCounts[ci] = csCount;
            }
            out.flush();
        }

        int uniqueVerified = 0;
        for (int i = 0; i < callMultiplicity.length; i++) {
            if (callMultiplicity[i] != 1) {
                throw new IllegalStateException("missing or duplicate call-site ordinal " + i);
            }
            uniqueVerified++;
        }

        long expectedBytes = 1179648L * RECORD_STRIDE_BYTES;
        if (totalRecords != 1179648L || uniqueVerified != 1179648 || Files.size(outBin) != expectedBytes) {
            throw new IllegalStateException("incomplete JVM reference binary output");
        }

        int oobVerified = 0;
        for (int ci = 0; ci < 3; ci++) {
            for (int[] bad : ILLEGAL_2BYTE_SLICES) {
                try {
                    callSlice2Raw(ci, (byte) 0x41, (byte) 0x42, bad[0], bad[1]);
                    throw new IllegalStateException("expected StringIndexOutOfBoundsException for " + bad[0] + "," + bad[1]);
                } catch (StringIndexOutOfBoundsException expected) {
                    oobVerified++;
                }
            }
        }

        String meta = "{\n"
            + "  \"loadedClassSha256\": \"" + clsSha + "\",\n"
            + "  \"javaVersion\": \"" + jsonEscape(System.getProperty("java.version")) + "\",\n"
            + "  \"javaRuntimeVersion\": \"" + jsonEscape(System.getProperty("java.runtime.version")) + "\",\n"
            + "  \"javaVmName\": \"" + jsonEscape(System.getProperty("java.vm.name")) + "\",\n"
            + "  \"javaVendor\": \"" + jsonEscape(System.getProperty("java.vendor")) + "\",\n"
            + "  \"javaHome\": \"" + jsonEscape(System.getProperty("java.home")) + "\",\n"
            + "  \"charsets\": [\"UTF_8\", \"US_ASCII\", \"ISO_8859_1\"],\n"
            + "  \"perCharsetRecords\": [" + perCharsetCounts[0] + ", " + perCharsetCounts[1] + ", " + perCharsetCounts[2] + "],\n"
            + "  \"totalRecords\": " + totalRecords + ",\n"
            + "  \"recordStrideBytes\": " + RECORD_STRIDE_BYTES + ",\n"
            + "  \"callSiteOrdinalsVerifiedUnique\": " + uniqueVerified + ",\n"
            + "  \"rawBinaryBytes\": " + Files.size(outBin) + ",\n"
            + "  \"illegalProbesThrewSioobe\": " + oobVerified + "\n"
            + "}\n";
        Files.writeString(outMetaJson, meta);
    }

    private static Charset resolveExplicitCharset(String name) {
        return switch (name) {
            case "UTF_8" -> StandardCharsets.UTF_8;
            case "US_ASCII" -> StandardCharsets.US_ASCII;
            case "ISO_8859_1" -> StandardCharsets.ISO_8859_1;
            default -> throw new IllegalArgumentException("unsupported explicit charset " + name);
        };
    }

    private static void runTargeted4(Path inTsv, Path outTsv) throws Exception {
        String clsSha = loadedClassSha256();
        StringBuilder sb = new StringBuilder();
        sb.append("#loadedClassSha256=").append(clsSha).append('\n');
        for (String line : Files.readAllLines(inTsv)) {
            String trimmed = line.trim();
            if (trimmed.isEmpty() || trimmed.startsWith("#")) {
                continue;
            }
            String[] parts = trimmed.split("\t");
            if (parts.length != 5) {
                throw new IllegalArgumentException("bad TSV line: " + line);
            }
            String caseId = parts[0];
            String csName = parts[1];
            Charset cs = resolveExplicitCharset(csName);
            String[] byteStrs = parts[2].split(",");
            if (byteStrs.length != 4) {
                throw new IllegalArgumentException("expected 4 bytes for targeted4: " + parts[2]);
            }
            byte b0 = (byte) Integer.parseInt(byteStrs[0]);
            byte b1 = (byte) Integer.parseInt(byteStrs[1]);
            byte b2 = (byte) Integer.parseInt(byteStrs[2]);
            byte b3 = (byte) Integer.parseInt(byteStrs[3]);
            int off = Integer.parseInt(parts[3]);
            int len = Integer.parseInt(parts[4]);
            try {
                String res;
                if (cs == StandardCharsets.UTF_8) {
                    res = slice4Utf8(b0, b1, b2, b3, off, len);
                } else {
                    res = new String(new byte[] {b0, b1, b2, b3}, off, len, cs);
                }
                sb.append(caseId).append("\tOK\t").append(res.length()).append('\t');
                for (int i = 0; i < res.length(); i++) {
                    if (i > 0) {
                        sb.append(',');
                    }
                    sb.append((int) res.charAt(i));
                }
                sb.append('\n');
            } catch (StringIndexOutOfBoundsException ex) {
                sb.append(caseId).append("\tSIOOBE\t0\t\n");
            }
        }
        Files.writeString(outTsv, sb.toString());
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 3 && args[0].equals("exhaustive2")) {
            runExhaustive2(Path.of(args[1]), Path.of(args[2]));
            return;
        }
        if (args.length == 3 && args[0].equals("targeted4")) {
            runTargeted4(Path.of(args[1]), Path.of(args[2]));
            return;
        }
        throw new IllegalArgumentException("usage: DecoderSliceOracle <exhaustive2 OUT_BIN OUT_META | targeted4 IN_TSV OUT_TSV>");
    }
}
