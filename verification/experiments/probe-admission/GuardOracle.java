/**
 * Real-JVM guard and target-method oracle for Q141 (verification/experiments/probe-admission).
 *
 * Compiled into a disposable scratch directory under ~/.cache/in-the-loop/ alongside
 * lib/tests/fixtures/arithmetic/Whole.java. Evaluates the raw decimal i64 witness before
 * display formatting against the declared --assume guard and checks Whole.upToTwelve /
 * Whole.twelveIsLater on the running JVM.
 */
public final class GuardOracle {
    private GuardOracle() {}

    private static boolean evalGuard(String guardId, long millis) {
        if ("broad_calendar_range".equals(guardId)) {
            return millis >= -62167219200000L && millis <= 253402300799999L;
        }
        if ("negative_non_i32_range".equals(guardId)) {
            return millis >= -62167219200000L && millis <= -4294967297L;
        }
        if ("disjoint_two_branch_range".equals(guardId)) {
            return millis <= -8640000000L || millis >= 8640000000L;
        }
        if ("narrow_non_cyclic_range".equals(guardId)) {
            return millis >= 0L && millis < 100L;
        }
        if ("vacuous_contradiction".equals(guardId)) {
            return millis > 0L && millis < 0L;
        }
        if ("nonnegative_epoch_onward".equals(guardId)) {
            return millis >= 0L;
        }
        if ("empty_guard".equals(guardId)) {
            return true;
        }
        if (guardId.startsWith("range:")) {
            String[] parts = guardId.split(":");
            if (parts.length != 3) {
                throw new IllegalArgumentException("bad range spec: " + guardId);
            }
            long lo = Long.parseLong(parts[1]);
            long hi = Long.parseLong(parts[2]);
            return millis >= lo && millis <= hi;
        }
        if (guardId.startsWith("disjoint:")) {
            String[] parts = guardId.split(":");
            if (parts.length != 3) {
                throw new IllegalArgumentException("bad disjoint spec: " + guardId);
            }
            long upperNeg = Long.parseLong(parts[1]);
            long lowerPos = Long.parseLong(parts[2]);
            return millis <= upperNeg || millis >= lowerPos;
        }
        throw new IllegalArgumentException("unsupported guard_id: " + guardId);
    }

    private static String escapeJson(String s) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch == '\\' || ch == '"') {
                sb.append('\\').append(ch);
            } else if (ch == '\n') {
                sb.append("\\n");
            } else {
                sb.append(ch);
            }
        }
        return sb.toString();
    }

    public static void main(String[] args) {
        if (args.length < 2) {
            throw new IllegalArgumentException("usage: GuardOracle <guard_id> <raw_decimal_long>");
        }
        String guardId = args[0];
        String rawDecimal = args[1].trim();
        long w = Long.parseLong(rawDecimal);
        String hex = String.format("0x%016x", w);

        StringBuilder bits = new StringBuilder("[");
        for (int k = 0; k < 64; k++) {
            if (k > 0) {
                bits.append(',');
            }
            bits.append((w >>> k) & 1L);
        }
        bits.append(']');

        boolean guardHolds = evalGuard(guardId, w);
        boolean upToTwelve = Whole.upToTwelve(w);
        boolean twelveIsLater = Whole.twelveIsLater(w);

        long[] probes = new long[] {
            w,
            0L,
            15L,
            -1L,
            -2_400_000L,
            -4_294_967_297L,
            -8_640_000_001L,
            -35_184_372_188_832L,
            -62_167_219_200_000L,
            86_400_000L,
            253_402_300_799_999L,
            Long.MIN_VALUE,
            Long.MAX_VALUE
        };

        Long refutingUpToTwelve = null;
        Long refutingTwelveIsLater = null;
        for (int i = 0; i < probes.length; i++) {
            long candidate = probes[i];
            if (!evalGuard(guardId, candidate)) {
                continue;
            }
            if (refutingUpToTwelve == null && !Whole.upToTwelve(candidate)) {
                refutingUpToTwelve = Long.valueOf(candidate);
            }
            if (refutingTwelveIsLater == null && !Whole.twelveIsLater(candidate)) {
                refutingTwelveIsLater = Long.valueOf(candidate);
            }
        }

        String runtimeVersion = System.getProperty("java.runtime.version", "unknown");
        StringBuilder out = new StringBuilder();
        out.append("{\n");
        out.append("  \"java_runtime_version\": \"").append(escapeJson(runtimeVersion)).append("\",\n");
        out.append("  \"guard_id\": \"").append(escapeJson(guardId)).append("\",\n");
        out.append("  \"raw_decimal\": \"").append(escapeJson(rawDecimal)).append("\",\n");
        out.append("  \"typed_i64\": ").append(w).append(",\n");
        out.append("  \"typed_i64_str\": \"").append(w).append("\",\n");
        out.append("  \"u64_hex\": \"").append(hex).append("\",\n");
        out.append("  \"lsb_first_bits\": ").append(bits).append(",\n");
        out.append("  \"guard_holds\": ").append(guardHolds).append(",\n");
        out.append("  \"up_to_twelve\": ").append(upToTwelve).append(",\n");
        out.append("  \"twelve_is_later\": ").append(twelveIsLater).append(",\n");
        out.append("  \"refuting_jvm_witness_up_to_twelve\": ")
            .append(refutingUpToTwelve == null ? "null" : "\"" + refutingUpToTwelve + "\"")
            .append(",\n");
        out.append("  \"refuting_jvm_witness_twelve_is_later\": ")
            .append(refutingTwelveIsLater == null ? "null" : "\"" + refutingTwelveIsLater + "\"")
            .append("\n");
        out.append("}\n");
        System.out.print(out.toString());
    }
}
