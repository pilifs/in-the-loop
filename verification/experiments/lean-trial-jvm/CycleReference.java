import java.io.BufferedReader;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Independent real-JVM reference and witness verifier for Q118 (lean-trial-jvm).
 *
 * Uses arbitrary-precision BigInteger arithmetic and explicit Euclidean/floor
 * division for negative dividends so no intermediate bound, scaled origin, or
 * reconstruction can wrap at 64 or 128 bits.
 */
public final class CycleReference {
    private static final BigInteger TWO = BigInteger.valueOf(2L);
    private static final BigInteger THREE = BigInteger.valueOf(3L);

    private CycleReference() {}

    /** Explicit floor division and remainder for positive divisor d: a = d * q + r with 0 <= r < d. */
    public static BigInteger[] floorDivMod(BigInteger a, BigInteger d) {
        if (d.signum() <= 0) {
            throw new IllegalArgumentException("divisor must be positive: " + d);
        }
        BigInteger[] qr = a.divideAndRemainder(d);
        if (qr[1].signum() < 0) {
            return new BigInteger[] { qr[0].subtract(BigInteger.ONE), qr[1].add(d) };
        }
        return qr;
    }

    public static BigInteger floorDiv(BigInteger a, BigInteger d) {
        return floorDivMod(a, d)[0];
    }

    public static BigInteger floorMod(BigInteger a, BigInteger d) {
        return floorDivMod(a, d)[1];
    }

    public static BigInteger minSigned(int width) {
        return BigInteger.ONE.shiftLeft(width - 1).negate();
    }

    public static BigInteger maxSigned(int width) {
        return BigInteger.ONE.shiftLeft(width - 1).subtract(BigInteger.ONE);
    }

    public static boolean fitsSigned(BigInteger v, int width) {
        return v.compareTo(minSigned(width)) >= 0 && v.compareTo(maxSigned(width)) <= 0;
    }

    /** Wrap an arbitrary integer modulo 2^width to its signed two's-complement value. */
    public static BigInteger wrapSigned(BigInteger v, int width) {
        BigInteger modulus = BigInteger.ONE.shiftLeft(width);
        BigInteger half = BigInteger.ONE.shiftLeft(width - 1);
        BigInteger rem = floorMod(v, modulus);
        return rem.compareTo(half) >= 0 ? rem.subtract(modulus) : rem;
    }

    public static final class ShapeSpec {
        public final int width;
        public final BigInteger least;
        public final BigInteger most;
        public final BigInteger size;
        public final BigInteger unitSize;
        public final BigInteger unitConstant;
        public final BigInteger offset;
        public final int terms;

        public final BigInteger endsLow;
        public final BigInteger endsHigh;
        public final BigInteger firstRaw;
        public final BigInteger lastRaw;
        public final BigInteger originRaw;
        public final boolean firstLastFits;
        public final boolean originFits;
        public final boolean termsFits;
        public final boolean fallsBackToZero;
        public final String expectedBranch;

        public final BigInteger effOffset;
        public final BigInteger effUnitConstant;
        public final BigInteger effFirst;
        public final BigInteger effLast;
        public final BigInteger effOrigin;

        public ShapeSpec(
                int width,
                BigInteger least,
                BigInteger most,
                BigInteger size,
                BigInteger unitSize,
                BigInteger unitConstant,
                BigInteger offset) {
            this.width = width;
            this.least = least;
            this.most = most;
            this.size = size;
            this.unitSize = unitSize;
            this.unitConstant = unitConstant;
            this.offset = offset;
            this.terms = 3; // 2 + (1 + 0) for one unit with no extra words

            this.endsLow = floorDiv(least.add(unitConstant), unitSize);
            this.endsHigh = floorDiv(most.add(unitConstant), unitSize);
            this.firstRaw = floorDiv(endsLow.subtract(offset), size);
            this.lastRaw = floorDiv(endsHigh.subtract(offset), size);
            this.originRaw = offset.multiply(unitSize).subtract(unitConstant);

            this.firstLastFits = fitsSigned(firstRaw, width) && fitsSigned(lastRaw, width);
            this.originFits = fitsSigned(originRaw, width);
            this.termsFits = terms <= 16;
            this.fallsBackToZero = !(firstLastFits && originFits && termsFits);
            this.expectedBranch = fallsBackToZero ? "fallback_zero_origin" : "ordinary_direct";

            if (fallsBackToZero) {
                this.effOffset = BigInteger.ZERO;
                this.effUnitConstant = BigInteger.ZERO;
                BigInteger fbEndsLow = floorDiv(least, unitSize);
                BigInteger fbEndsHigh = floorDiv(most, unitSize);
                this.effFirst = floorDiv(fbEndsLow, size);
                this.effLast = floorDiv(fbEndsHigh, size);
                this.effOrigin = BigInteger.ZERO;
            } else {
                this.effOffset = offset;
                this.effUnitConstant = unitConstant;
                this.effFirst = firstRaw;
                this.effLast = lastRaw;
                this.effOrigin = originRaw;
            }
        }
    }

    public static final class Decomposition {
        public final BigInteger x;
        public final boolean inRange;
        public final BigInteger c;
        public final BigInteger p;
        public final BigInteger r;
        public final BigInteger reconstructedExact;
        public final BigInteger reconstructedWrapped;
        public final boolean boundsHold;
        public final boolean noWrap;

        // Raw (without zero-origin fallback) analysis, showing what happens when safeguard is removed.
        public final BigInteger rawC;
        public final BigInteger rawP;
        public final BigInteger rawR;
        public final BigInteger rawReconstructedExact;
        public final BigInteger rawWrappedOriginSum;
        public final boolean rawWrappedOriginSumFits;

        Decomposition(
                BigInteger x,
                boolean inRange,
                BigInteger c,
                BigInteger p,
                BigInteger r,
                BigInteger reconstructedExact,
                BigInteger reconstructedWrapped,
                boolean boundsHold,
                boolean noWrap,
                BigInteger rawC,
                BigInteger rawP,
                BigInteger rawR,
                BigInteger rawReconstructedExact,
                BigInteger rawWrappedOriginSum,
                boolean rawWrappedOriginSumFits) {
            this.x = x;
            this.inRange = inRange;
            this.c = c;
            this.p = p;
            this.r = r;
            this.reconstructedExact = reconstructedExact;
            this.reconstructedWrapped = reconstructedWrapped;
            this.boundsHold = boundsHold;
            this.noWrap = noWrap;
            this.rawC = rawC;
            this.rawP = rawP;
            this.rawR = rawR;
            this.rawReconstructedExact = rawReconstructedExact;
            this.rawWrappedOriginSum = rawWrappedOriginSum;
            this.rawWrappedOriginSumFits = rawWrappedOriginSumFits;
        }
    }

    public static Decomposition decompose(ShapeSpec spec, BigInteger x) {
        boolean inRange = x.compareTo(spec.least) >= 0 && x.compareTo(spec.most) <= 0;

        BigInteger[] ur = floorDivMod(x.add(spec.effUnitConstant), spec.unitSize);
        BigInteger u = ur[0];
        BigInteger r = ur[1];
        BigInteger[] cp = floorDivMod(u.subtract(spec.effOffset), spec.size);
        BigInteger c = cp[0];
        BigInteger p = cp[1];

        BigInteger inner = spec.size.multiply(c).add(p).add(spec.effOffset);
        BigInteger exact = inner.multiply(spec.unitSize).add(r).subtract(spec.effUnitConstant);
        BigInteger wrapped = wrapSigned(exact, spec.width);
        boolean cInBounds = c.compareTo(spec.effFirst) >= 0 && c.compareTo(spec.effLast) <= 0;
        boolean pInBounds = p.signum() >= 0 && p.compareTo(spec.size) < 0;
        boolean rInBounds = r.signum() >= 0 && r.compareTo(spec.unitSize) < 0;
        boolean noWrap = fitsSigned(exact, spec.width) && exact.equals(wrapped);
        boolean boundsHold = inRange && cInBounds && pInBounds && rInBounds && noWrap && exact.equals(x);

        BigInteger[] rawUr = floorDivMod(x.add(spec.unitConstant), spec.unitSize);
        BigInteger[] rawCp = floorDivMod(rawUr[0].subtract(spec.offset), spec.size);
        BigInteger rawC = rawCp[0];
        BigInteger rawP = rawCp[1];
        BigInteger rawR = rawUr[1];
        BigInteger rawExact = spec.size.multiply(rawC).add(rawP).add(spec.offset)
                .multiply(spec.unitSize).add(rawR).subtract(spec.unitConstant);
        BigInteger wrappedOrigin = wrapSigned(spec.originRaw, spec.width);
        BigInteger rawWrappedOriginSum = wrappedOrigin
                .add(spec.size.multiply(spec.unitSize).multiply(rawC))
                .add(spec.unitSize.multiply(rawP))
                .add(rawR);
        boolean rawWrappedOriginSumFits = fitsSigned(rawWrappedOriginSum, spec.width);

        return new Decomposition(
                x, inRange, c, p, r, exact, wrapped, boundsHold, noWrap,
                rawC, rawP, rawR, rawExact, rawWrappedOriginSum, rawWrappedOriginSumFits);
    }

    private static String sha256Hex(byte[] bytes) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest = md.digest(bytes);
        StringBuilder sb = new StringBuilder(digest.length * 2);
        for (byte b : digest) {
            sb.append(String.format("%02x", b & 0xff));
        }
        return sb.toString();
    }

    private static byte[] readLoadedClassBytes(Class<?> cls) throws Exception {
        String resource = "/" + cls.getName().replace('.', '/') + ".class";
        try (InputStream in = cls.getResourceAsStream(resource)) {
            if (in == null) {
                throw new IllegalStateException("missing class resource: " + resource);
            }
            return in.readAllBytes();
        }
    }

    private static String esc(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t");
    }

    private static String jdkJson() {
        return "{"
                + "\"java_version\":\"" + esc(System.getProperty("java.version")) + "\","
                + "\"java_runtime_version\":\"" + esc(System.getProperty("java.runtime.version")) + "\","
                + "\"java_vm_name\":\"" + esc(System.getProperty("java.vm.name")) + "\","
                + "\"java_vm_version\":\"" + esc(System.getProperty("java.vm.version")) + "\","
                + "\"java_vendor\":\"" + esc(System.getProperty("java.vendor")) + "\","
                + "\"java_home\":\"" + esc(System.getProperty("java.home")) + "\""
                + "}";
    }

    private static List<BigInteger> readUniqueInputs(Path path) throws Exception {
        List<BigInteger> inputs = new ArrayList<>();
        Set<BigInteger> seen = new LinkedHashSet<>();
        try (BufferedReader br = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = br.readLine()) != null) {
                String trimmed = line.trim();
                if (!trimmed.isEmpty() && !trimmed.startsWith("#")) {
                    BigInteger x = new BigInteger(trimmed);
                    if (!seen.add(x)) {
                        throw new IllegalStateException("duplicate input x=" + x + " in " + path);
                    }
                    inputs.add(x);
                }
            }
        }
        if (inputs.isEmpty()) {
            throw new IllegalStateException("inputs-file is empty: " + path);
        }
        return inputs;
    }

    private static void runSelfTest() {
        long[] points = {
            Long.MIN_VALUE, Long.MIN_VALUE + 1, Long.MIN_VALUE + 2,
            -2_400_001L, -2_400_000L, -7L, -6L, -5L, -2L, -1L,
            0L, 1L, 2L, 5L, 6L, 7L,
            Long.MAX_VALUE - 2, Long.MAX_VALUE - 1, Long.MAX_VALUE
        };
        for (long off : new long[] { 0L, Long.MAX_VALUE }) {
            ShapeSpec spec = new ShapeSpec(
                    64,
                    minSigned(64),
                    maxSigned(64),
                    THREE,
                    TWO,
                    BigInteger.ZERO,
                    BigInteger.valueOf(off));
            if (off == 0L && spec.fallsBackToZero) {
                throw new AssertionError("offset 0 unexpectedly fell back");
            }
            if (off == Long.MAX_VALUE && (!spec.fallsBackToZero || spec.originFits || !spec.firstLastFits)) {
                throw new AssertionError("offset Long.MAX_VALUE fallback analysis wrong");
            }
            for (long v : points) {
                BigInteger x = BigInteger.valueOf(v);
                Decomposition d = decompose(spec, x);
                if (!d.inRange || !d.boundsHold || !d.noWrap || !d.reconstructedExact.equals(x)) {
                    throw new AssertionError("decomposition failed at x=" + v + " off=" + off);
                }
                BigInteger two3cpr = TWO.multiply(THREE.multiply(d.c).add(d.p)).add(d.r);
                if (!two3cpr.equals(x)) {
                    throw new AssertionError("2(3c + p) + r != x at x=" + v);
                }
                if (off == Long.MAX_VALUE && d.rawWrappedOriginSumFits) {
                    throw new AssertionError("raw wrapped origin sum unexpectedly fit i64 at x=" + v);
                }
            }
        }
        System.out.println("{\"selftest\":\"ok\",\"jdk\":" + jdkJson() + "}");
    }

    private static Map<String, String> parseFlags(String[] args, int start) {
        Map<String, String> map = new LinkedHashMap<>();
        for (int i = start; i < args.length; i += 2) {
            if (i + 1 >= args.length || !args[i].startsWith("--")) {
                throw new IllegalArgumentException("expected --flag value at index " + i);
            }
            map.put(args[i].substring(2), args[i + 1]);
        }
        return map;
    }

    /**
     * Mode: reference
     * Reads inputs (one unique decimal integer per line) and optional Rust probe TSV lines:
     * x \t cand_ok \t cand_word \t sat_status \t sat_c \t sat_p \t sat_r \t sat_word \t unique_status \t eff_offset \t eff_unit_const \t eff_first \t eff_last
     *
     * Strictly rejects empty TSVs when --rust-tsv is supplied, duplicate rows, wrong column counts,
     * and distinguishes evaluator-vs-solver contradictions (cand_ok && cand_word==x with sat_status==UNSAT)
     * and candidate reconstruction mismatches from clean confirmed losses.
     */
    private static void runReference(Map<String, String> flags) throws Exception {
        int width = Integer.parseInt(flags.getOrDefault("width", "64"));
        BigInteger least = new BigInteger(flags.getOrDefault("least", minSigned(width).toString()));
        BigInteger most = new BigInteger(flags.getOrDefault("most", maxSigned(width).toString()));
        BigInteger size = new BigInteger(flags.get("size"));
        BigInteger unitSize = new BigInteger(flags.get("unit-size"));
        BigInteger unitConst = new BigInteger(flags.getOrDefault("unit-const", "0"));
        BigInteger offset = new BigInteger(flags.get("offset"));

        ShapeSpec spec = new ShapeSpec(width, least, most, size, unitSize, unitConst, offset);
        List<BigInteger> inputs = readUniqueInputs(Path.of(flags.get("inputs-file")));

        boolean hasRustTsv = flags.containsKey("rust-tsv");
        Map<BigInteger, String[]> rustRows = new LinkedHashMap<>();
        if (hasRustTsv) {
            Path tsvPath = Path.of(flags.get("rust-tsv"));
            try (BufferedReader br = Files.newBufferedReader(tsvPath, StandardCharsets.UTF_8)) {
                String line;
                int lineNo = 0;
                while ((line = br.readLine()) != null) {
                    lineNo++;
                    String trimmed = line.trim();
                    if (trimmed.isEmpty() || trimmed.startsWith("#")) continue;
                    String[] parts = trimmed.split("\t", -1);
                    if (parts.length != 13) {
                        throw new IllegalStateException(
                                "malformed Rust TSV at line " + lineNo + ": expected 13 columns, got " + parts.length);
                    }
                    BigInteger key = new BigInteger(parts[0]);
                    if (rustRows.containsKey(key)) {
                        throw new IllegalStateException("duplicate Rust TSV row for x=" + key);
                    }
                    rustRows.put(key, parts);
                }
            }
            if (rustRows.size() != inputs.size()) {
                throw new IllegalStateException(
                        "Rust TSV row count mismatch: expected " + inputs.size() + " rows, got " + rustRows.size());
            }
        }

        int total = inputs.size();
        int refAdmittedCount = 0;
        int candAcceptedCount = 0;
        int candReconstructedCount = 0;
        int candMismatchCount = 0;
        int satAdmittedCount = 0;
        int satValidNoWrapCount = 0;
        int satMatchesCanonicalCount = 0;
        int satUniqueAtPointCount = 0;
        int satUnsatLostCount = 0;
        int internalContradictionCount = 0;
        int satTimeoutUnknownCount = 0;
        int unconfirmedLossCount = 0;
        int wrongReconstructionCount = 0;

        List<String> notableRecords = new ArrayList<>();
        List<String> mismatchRecords = new ArrayList<>();

        BigInteger[] sharedHighlight = {
            minSigned(64),
            BigInteger.valueOf(-2_400_001L),
            BigInteger.valueOf(-2_400_000L),
            BigInteger.valueOf(-1L),
            BigInteger.ZERO,
            BigInteger.ONE,
            maxSigned(64)
        };

        for (BigInteger x : inputs) {
            Decomposition d = decompose(spec, x);
            if (d.inRange && d.boundsHold) {
                refAdmittedCount++;
            }
            boolean highlight = false;
            for (BigInteger h : sharedHighlight) {
                if (x.equals(h)) {
                    highlight = true;
                    break;
                }
            }

            String rustSummary = "null";
            if (hasRustTsv) {
                String[] row = rustRows.get(x);
                if (row == null) {
                    throw new IllegalStateException("missing Rust TSV row for x=" + x);
                }
                boolean candOk = "1".equals(row[1]) || "true".equalsIgnoreCase(row[1]);
                BigInteger candWord = new BigInteger(row[2]);
                String satStatus = row[3];
                String uniqueStatus = row[8];
                BigInteger rustEffOffset = new BigInteger(row[9]);
                BigInteger rustEffUnitConst = new BigInteger(row[10]);
                BigInteger rustEffFirst = new BigInteger(row[11]);
                BigInteger rustEffLast = new BigInteger(row[12]);

                boolean candReconstructsX = candWord.equals(x);
                if (candOk && candReconstructsX) {
                    candAcceptedCount++;
                }
                if (candReconstructsX) {
                    candReconstructedCount++;
                }

                boolean pointMismatch = false;
                String anomaly = "";
                if ((candOk && !candReconstructsX) || (d.inRange && !candReconstructsX)) {
                    candMismatchCount++;
                    pointMismatch = true;
                    anomaly = "cand_word_mismatch";
                } else if (d.inRange && !candOk) {
                    candMismatchCount++;
                    pointMismatch = true;
                    anomaly = "candidate_rejected";
                }

                String satDetail = "";
                if ("SAT".equals(satStatus)) {
                    satAdmittedCount++;
                    BigInteger satC = new BigInteger(row[4]);
                    BigInteger satP = new BigInteger(row[5]);
                    BigInteger satR = new BigInteger(row[6]);
                    BigInteger satWord = new BigInteger(row[7]);

                    BigInteger satExact = size.multiply(satC).add(satP).add(rustEffOffset)
                            .multiply(unitSize).add(satR).subtract(rustEffUnitConst);
                    boolean satBounds = satC.compareTo(rustEffFirst) >= 0
                            && satC.compareTo(rustEffLast) <= 0
                            && satP.signum() >= 0 && satP.compareTo(size) < 0
                            && satR.signum() >= 0 && satR.compareTo(unitSize) < 0;
                    boolean satNoWrap = fitsSigned(satExact, width)
                            && wrapSigned(satExact, width).equals(satExact);
                    boolean satReconstructs = satExact.equals(x) && satWord.equals(x);

                    if (satBounds && satNoWrap && satReconstructs && d.inRange) {
                        satValidNoWrapCount++;
                    } else {
                        wrongReconstructionCount++;
                        pointMismatch = true;
                        anomaly = "wrong_sat_reconstruction_or_bounds";
                    }
                    if (satC.equals(d.c) && satP.equals(d.p) && satR.equals(d.r)) {
                        satMatchesCanonicalCount++;
                    }
                    if ("UNIQUE".equals(uniqueStatus)) {
                        satUniqueAtPointCount++;
                    }
                    satDetail = ",\"sat_c\":\"" + satC + "\",\"sat_p\":\"" + satP
                            + "\",\"sat_r\":\"" + satR + "\",\"sat_word\":\"" + satWord
                            + "\",\"sat_exact\":\"" + satExact + "\",\"sat_no_wrap\":" + satNoWrap
                            + ",\"unique_at_point\":\"" + esc(uniqueStatus) + "\"";
                } else if ("UNSAT".equals(satStatus)) {
                    if (candOk && candReconstructsX) {
                        // Contradiction: candidate witness satisfied all conditions & reconstructed x,
                        // yet solver reported UNSAT! Never count as a clean confirmed loss.
                        internalContradictionCount++;
                        pointMismatch = true;
                        anomaly = "contradiction_cand_ok_but_sat_unsat";
                    } else if (d.inRange) {
                        satUnsatLostCount++;
                        pointMismatch = true;
                        if (anomaly.isEmpty()) anomaly = "confirmed_lost_input";
                    }
                } else if ("CANDIDATE_ONLY_FAIL".equals(satStatus)) {
                    if (candOk && candReconstructsX) {
                        internalContradictionCount++;
                        pointMismatch = true;
                        anomaly = "contradiction_cand_ok_but_candidate_fail_status";
                    } else if (d.inRange) {
                        unconfirmedLossCount++;
                        pointMismatch = true;
                        anomaly = "unconfirmed_candidate_only_loss";
                    }
                } else if ("UNKNOWN".equals(satStatus)) {
                    satTimeoutUnknownCount++;
                    pointMismatch = true;
                    anomaly = "solver_unknown_or_budget";
                } else {
                    throw new IllegalStateException("unknown sat_status '" + satStatus + "' for x=" + x);
                }

                rustSummary = "{\"cand_ok\":" + candOk
                        + ",\"cand_word\":\"" + candWord + "\""
                        + ",\"sat_status\":\"" + esc(satStatus) + "\""
                        + (anomaly.isEmpty() ? "" : ",\"anomaly\":\"" + esc(anomaly) + "\"")
                        + satDetail
                        + "}";

                if (pointMismatch && mismatchRecords.size() < 24) {
                    mismatchRecords.add("{\"x\":\"" + x + "\",\"ref_c\":\"" + d.c
                            + "\",\"ref_p\":\"" + d.p + "\",\"ref_r\":\"" + d.r
                            + "\",\"raw_wrapped_origin_sum\":\"" + d.rawWrappedOriginSum
                            + "\",\"rust\":" + rustSummary + "}");
                }
            }

            if (highlight) {
                notableRecords.add("{\"x\":\"" + x
                        + "\",\"in_range\":" + d.inRange
                        + ",\"c\":\"" + d.c
                        + "\",\"p\":\"" + d.p
                        + "\",\"r\":\"" + d.r
                        + "\",\"reconstructed_exact\":\"" + d.reconstructedExact
                        + "\",\"no_wrap\":" + d.noWrap
                        + ",\"raw_c\":\"" + d.rawC
                        + "\",\"raw_p\":\"" + d.rawP
                        + "\",\"raw_r\":\"" + d.rawR
                        + "\",\"raw_wrapped_origin_sum\":\"" + d.rawWrappedOriginSum
                        + "\",\"raw_wrapped_origin_sum_fits\":" + d.rawWrappedOriginSumFits
                        + ",\"rust\":" + rustSummary
                        + "}");
            }
        }

        StringBuilder out = new StringBuilder();
        out.append("{");
        out.append("\"jdk\":").append(jdkJson()).append(",");
        out.append("\"shape\":{")
                .append("\"width\":").append(spec.width).append(",")
                .append("\"least\":\"").append(spec.least).append("\",")
                .append("\"most\":\"").append(spec.most).append("\",")
                .append("\"size\":\"").append(spec.size).append("\",")
                .append("\"unit_size\":\"").append(spec.unitSize).append("\",")
                .append("\"unit_constant\":\"").append(spec.unitConstant).append("\",")
                .append("\"offset\":\"").append(spec.offset).append("\",")
                .append("\"ends_low\":\"").append(spec.endsLow).append("\",")
                .append("\"ends_high\":\"").append(spec.endsHigh).append("\",")
                .append("\"first_raw\":\"").append(spec.firstRaw).append("\",")
                .append("\"last_raw\":\"").append(spec.lastRaw).append("\",")
                .append("\"origin_raw\":\"").append(spec.originRaw).append("\",")
                .append("\"first_last_fits\":").append(spec.firstLastFits).append(",")
                .append("\"origin_fits\":").append(spec.originFits).append(",")
                .append("\"terms_fits\":").append(spec.termsFits).append(",")
                .append("\"falls_back_to_zero\":").append(spec.fallsBackToZero).append(",")
                .append("\"expected_branch\":\"").append(spec.expectedBranch).append("\",")
                .append("\"eff_offset\":\"").append(spec.effOffset).append("\",")
                .append("\"eff_unit_constant\":\"").append(spec.effUnitConstant).append("\",")
                .append("\"eff_first\":\"").append(spec.effFirst).append("\",")
                .append("\"eff_last\":\"").append(spec.effLast).append("\",")
                .append("\"eff_origin\":\"").append(spec.effOrigin).append("\"")
                .append("},");
        out.append("\"counts\":{")
                .append("\"has_rust_tsv\":").append(hasRustTsv).append(",")
                .append("\"sampled_inputs\":").append(total).append(",")
                .append("\"rust_rows_verified\":").append(rustRows.size()).append(",")
                .append("\"ref_admitted\":").append(refAdmittedCount).append(",")
                .append("\"cand_accepted\":").append(candAcceptedCount).append(",")
                .append("\"cand_reconstructed\":").append(candReconstructedCount).append(",")
                .append("\"cand_mismatches\":").append(candMismatchCount).append(",")
                .append("\"sat_admitted\":").append(satAdmittedCount).append(",")
                .append("\"sat_valid_no_wrap\":").append(satValidNoWrapCount).append(",")
                .append("\"sat_matches_canonical\":").append(satMatchesCanonicalCount).append(",")
                .append("\"sat_unique_at_point\":").append(satUniqueAtPointCount).append(",")
                .append("\"confirmed_lost_inputs\":").append(satUnsatLostCount).append(",")
                .append("\"internal_contradictions\":").append(internalContradictionCount).append(",")
                .append("\"unconfirmed_witness_losses\":").append(unconfirmedLossCount).append(",")
                .append("\"wrong_reconstructions\":").append(wrongReconstructionCount).append(",")
                .append("\"timeout_or_unknown\":").append(satTimeoutUnknownCount)
                .append("},");
        out.append("\"shared_points\":[").append(String.join(",", notableRecords)).append("],");
        out.append("\"first_mismatches\":[").append(String.join(",", mismatchRecords)).append("]");
        out.append("}");
        System.out.println(out);
    }

    /**
     * Mode: caller
     * Executes Whole.upToTwelve, Whole.twelveIsLater, and Cycles.roundedLessOn on the real JVM
     * against identical compiled .class files and replays every complete witness (both shrunk and
     * unshrunk found_inputs) against the exact full claim assertion.
     */
    private static void runCaller(Map<String, String> flags) throws Exception {
        Path wholeClassPath = Path.of(flags.get("whole-class"));
        Path cyclesClassPath = Path.of(flags.get("cycles-class"));

        String wholeDiskSha = sha256Hex(Files.readAllBytes(wholeClassPath));
        String cyclesDiskSha = sha256Hex(Files.readAllBytes(cyclesClassPath));

        Class<?> wholeCls = Class.forName("Whole");
        Class<?> cyclesCls = Class.forName("Cycles");

        String wholeLoadedSha = sha256Hex(readLoadedClassBytes(wholeCls));
        String cyclesLoadedSha = sha256Hex(readLoadedClassBytes(cyclesCls));
        if (!wholeDiskSha.equals(wholeLoadedSha)) {
            throw new IllegalStateException("Whole.class SHA mismatch: disk=" + wholeDiskSha + " loaded=" + wholeLoadedSha);
        }
        if (!cyclesDiskSha.equals(cyclesLoadedSha)) {
            throw new IllegalStateException("Cycles.class SHA mismatch: disk=" + cyclesDiskSha + " loaded=" + cyclesLoadedSha);
        }

        Method upToTwelve = wholeCls.getMethod("upToTwelve", long.class);
        Method twelveIsLater = wholeCls.getMethod("twelveIsLater", long.class);
        Method roundedLessOn = cyclesCls.getMethod("roundedLessOn", long.class, int.class);

        long[] requiredThree = { -2_400_001L, -2_400_000L, -1L };
        boolean[] expectedUpToTwelve = { true, true, true };
        boolean[] expectedTwelveIsLater = { true, false, false };

        List<String> threeChecks = new ArrayList<>();
        for (int i = 0; i < requiredThree.length; i++) {
            long m = requiredThree[i];
            boolean u = (Boolean) upToTwelve.invoke(null, m);
            boolean t = (Boolean) twelveIsLater.invoke(null, m);
            if (u != expectedUpToTwelve[i]) {
                throw new AssertionError("Whole.upToTwelve(" + m + ") = " + u + ", expected " + expectedUpToTwelve[i]);
            }
            if (t != expectedTwelveIsLater[i]) {
                throw new AssertionError("Whole.twelveIsLater(" + m + ") = " + t + ", expected " + expectedTwelveIsLater[i]);
            }
            long seconds = Math.floorDiv(m, 1000L);
            long day = Math.floorDiv(seconds, 86400L);
            long secOfDay = seconds - day * 86400L;
            long part = secOfDay / 7000L;
            threeChecks.add("{\"millis\":" + m
                    + ",\"seconds\":" + seconds
                    + ",\"day\":" + day
                    + ",\"second_of_day\":" + secOfDay
                    + ",\"part\":" + part
                    + ",\"upToTwelve\":" + u
                    + ",\"twelveIsLater\":" + t
                    + "}");
        }

        long[] extraWholePoints = {
            Long.MIN_VALUE, -62_167_219_200_000L, -86_400_000L, -2_400_001L, -2_400_000L, -1L,
            0L, 1L, 83_999_999L, 84_000_000L, 86_399_999L, 253_402_300_799_999L, Long.MAX_VALUE
        };
        List<String> extraChecks = new ArrayList<>();
        for (long m : extraWholePoints) {
            boolean u = (Boolean) upToTwelve.invoke(null, m);
            boolean t = (Boolean) twelveIsLater.invoke(null, m);
            extraChecks.add("{\"millis\":\"" + m + "\",\"upToTwelve\":" + u + ",\"twelveIsLater\":" + t + "}");
        }

        boolean r1094 = (Boolean) roundedLessOn.invoke(null, 1094L, 1094);
        boolean r1095 = (Boolean) roundedLessOn.invoke(null, 1095L, 1095);
        if (!r1094 || r1095) {
            throw new AssertionError("Cycles.roundedLessOn unexpected control result: 1094->" + r1094 + ", 1095->" + r1095);
        }

        // Replay complete witnesses from native checker if provided.
        // TSV lines: label \t witness_role \t class \t method \t guard_id \t claim_spec \t arg0 [\t arg1]
        List<String> witnessReplays = new ArrayList<>();
        if (flags.containsKey("witnesses-file")) {
            try (BufferedReader br = Files.newBufferedReader(Path.of(flags.get("witnesses-file")), StandardCharsets.UTF_8)) {
                String line;
                while ((line = br.readLine()) != null) {
                    String trimmed = line.trim();
                    if (trimmed.isEmpty() || trimmed.startsWith("#")) continue;
                    String[] parts = trimmed.split("\t", -1);
                    String label = parts[0];
                    String role = parts[1];
                    String clsName = parts[2];
                    String methodName = parts[3];
                    String guardId = parts[4];
                    String claimSpec = parts[5];
                    if ("Whole".equals(clsName)) {
                        long arg0 = Long.parseLong(parts[6]);
                        boolean guardHolds = evalWholeGuard(guardId, arg0);
                        Method m = wholeCls.getMethod(methodName, long.class);
                        boolean result = (Boolean) m.invoke(null, arg0);
                        boolean assertionHolds = evalClaimSpec(claimSpec, arg0, result);
                        boolean refutesFullClaim = guardHolds && !assertionHolds;
                        witnessReplays.add("{\"label\":\"" + esc(label)
                                + "\",\"witness_role\":\"" + esc(role)
                                + "\",\"target\":\"Whole#" + esc(methodName)
                                + "\",\"guard_id\":\"" + esc(guardId)
                                + "\",\"claim_spec\":\"" + esc(claimSpec)
                                + "\",\"args\":[\"" + arg0 + "\"]"
                                + ",\"jvm_guard_holds\":" + guardHolds
                                + ",\"jvm_method_return\":" + result
                                + ",\"jvm_assertion_holds\":" + assertionHolds
                                + ",\"jvm_refutes_full_claim\":" + refutesFullClaim
                                + "}");
                    } else if ("Cycles".equals(clsName) && "roundedLessOn".equals(methodName)) {
                        long day = Long.parseLong(parts[6]);
                        int inCycle = Integer.parseInt(parts[7]);
                        boolean guardHolds = evalCyclesGuard(guardId, day, inCycle);
                        boolean result = (Boolean) roundedLessOn.invoke(null, day, inCycle);
                        boolean assertionHolds = evalClaimSpec(claimSpec, day, result);
                        boolean refutesFullClaim = guardHolds && !assertionHolds;
                        witnessReplays.add("{\"label\":\"" + esc(label)
                                + "\",\"witness_role\":\"" + esc(role)
                                + "\",\"target\":\"Cycles#roundedLessOn\""
                                + ",\"guard_id\":\"" + esc(guardId)
                                + "\",\"claim_spec\":\"" + esc(claimSpec)
                                + "\",\"args\":[\"" + day + "\",\"" + inCycle + "\"]"
                                + ",\"jvm_guard_holds\":" + guardHolds
                                + ",\"jvm_method_return\":" + result
                                + ",\"jvm_assertion_holds\":" + assertionHolds
                                + ",\"jvm_refutes_full_claim\":" + refutesFullClaim
                                + "}");
                    } else {
                        throw new IllegalArgumentException("unsupported witness target: " + clsName + "#" + methodName);
                    }
                }
            }
        }

        StringBuilder out = new StringBuilder();
        out.append("{");
        out.append("\"jdk\":").append(jdkJson()).append(",");
        out.append("\"classes\":{")
                .append("\"Whole\":{\"path\":\"").append(esc(wholeClassPath.toString()))
                .append("\",\"disk_sha256\":\"").append(wholeDiskSha)
                .append("\",\"loaded_sha256\":\"").append(wholeLoadedSha).append("\"},")
                .append("\"Cycles\":{\"path\":\"").append(esc(cyclesClassPath.toString()))
                .append("\",\"disk_sha256\":\"").append(cyclesDiskSha)
                .append("\",\"loaded_sha256\":\"").append(cyclesLoadedSha).append("\"}")
                .append("},");
        out.append("\"whole_three_point_check\":[").append(String.join(",", threeChecks)).append("],");
        out.append("\"whole_extended_points\":[").append(String.join(",", extraChecks)).append("],");
        out.append("\"cycles_guard_control\":{")
                .append("\"at_1094_1094\":").append(r1094).append(",")
                .append("\"at_1095_1095\":").append(r1095)
                .append("},");
        out.append("\"witness_replays\":[").append(String.join(",", witnessReplays)).append("]");
        out.append("}");
        System.out.println(out);
    }

    private static boolean evalClaimSpec(String claimSpec, long firstArg, boolean result) {
        if ("result".equals(claimSpec)) {
            return result;
        }
        String[] parts = claimSpec.split(":", -1);
        if (parts.length == 3 && "millis_ne_or_eq".equals(parts[0])) {
            long pinned = Long.parseLong(parts[1]);
            boolean expected = Boolean.parseBoolean(parts[2]);
            return firstArg != pinned || result == expected;
        }
        if (parts.length == 3 && "millis_ne_or_ne".equals(parts[0])) {
            long pinned = Long.parseLong(parts[1]);
            boolean forbidden = Boolean.parseBoolean(parts[2]);
            return firstArg != pinned || result != forbidden;
        }
        throw new IllegalArgumentException("unknown claimSpec: " + claimSpec);
    }

    private static boolean evalWholeGuard(String guardId, long millis) {
        switch (guardId) {
            case "true":
                return true;
            case "years_0_to_9999":
                return millis >= -62_167_219_200_000L && millis <= 253_402_300_799_999L;
            case "at_-2400001":
                return millis == -2_400_001L;
            case "at_-2400000":
                return millis == -2_400_000L;
            case "at_-1":
                return millis == -1L;
            default:
                throw new IllegalArgumentException("unknown Whole guard_id: " + guardId);
        }
    }

    private static boolean evalCyclesGuard(String guardId, long day, int inCycle) {
        switch (guardId) {
            case "lt_1095":
                return day >= 0L && day <= 2305843009213693951L
                        && inCycle >= 0 && inCycle < 1095 && (day % 1461L) == inCycle;
            case "lt_1096":
                return day >= 0L && day <= 2305843009213693951L
                        && inCycle >= 0 && inCycle < 1096 && (day % 1461L) == inCycle;
            default:
                throw new IllegalArgumentException("unknown Cycles guard_id: " + guardId);
        }
    }

    private static void runCandidates(Map<String, String> flags) throws Exception {
        int width = Integer.parseInt(flags.getOrDefault("width", "64"));
        BigInteger least = new BigInteger(flags.getOrDefault("least", minSigned(width).toString()));
        BigInteger most = new BigInteger(flags.getOrDefault("most", maxSigned(width).toString()));
        BigInteger size = new BigInteger(flags.get("size"));
        BigInteger unitSize = new BigInteger(flags.get("unit-size"));
        BigInteger unitConst = new BigInteger(flags.getOrDefault("unit-const", "0"));
        BigInteger offset = new BigInteger(flags.get("offset"));
        boolean useRaw = "true".equalsIgnoreCase(flags.getOrDefault("raw", "false"));

        ShapeSpec spec = new ShapeSpec(width, least, most, size, unitSize, unitConst, offset);
        List<BigInteger> inputs = readUniqueInputs(Path.of(flags.get("inputs-file")));
        StringBuilder sb = new StringBuilder();
        for (BigInteger x : inputs) {
            Decomposition d = decompose(spec, x);
            BigInteger c = useRaw ? d.rawC : d.c;
            BigInteger p = useRaw ? d.rawP : d.p;
            BigInteger r = useRaw ? d.rawR : d.r;
            sb.append(x).append('\t').append(c).append('\t').append(p).append('\t').append(r).append('\n');
        }
        Files.writeString(Path.of(flags.get("out-file")), sb.toString(), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0 || "selftest".equals(args[0])) {
            runSelfTest();
            return;
        }
        Map<String, String> flags = parseFlags(args, 1);
        if ("candidates".equals(args[0])) {
            runCandidates(flags);
        } else if ("reference".equals(args[0])) {
            runReference(flags);
        } else if ("caller".equals(args[0])) {
            runCaller(flags);
        } else {
            throw new IllegalArgumentException("unknown mode: " + args[0]);
        }
    }
}
