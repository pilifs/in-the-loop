import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.StringJoiner;

import org.apache.commons.codec.binary.Base16;

public final class PublicCaller {
    private static byte[] alphabet() {
        byte[] digits = Arrays.copyOf("1023456789ABCD".getBytes(StandardCharsets.US_ASCII), 16);
        digits[14] = (byte) 254;
        digits[15] = (byte) 255;
        return digits;
    }

    private static byte[] ascii(String text) {
        return text.getBytes(StandardCharsets.US_ASCII);
    }

    private static byte[] single(int value) {
        return new byte[] {(byte) value};
    }

    private static int unsigned(byte[] result) {
        if (result.length != 1) {
            throw new AssertionError("Expected one byte, received " + result.length);
        }
        return Byte.toUnsignedInt(result[0]);
    }

    private static Base16 configured() {
        return Base16.builder().setEncodeTable(alphabet()).get();
    }

    private static String wireLiteral(String literal) {
        return Integer.toString(unsigned(configured().decode(ascii(literal))));
    }

    private static String decodeText(Base16 codec, String text) {
        try {
            return Integer.toString(unsigned(codec.decode(text)));
        } catch (IllegalArgumentException ex) {
            if (ex.getClass() != IllegalArgumentException.class) {
                throw ex;
            }
            return "IAE";
        }
    }

    private static String spellingAndLiteral(Base16 codec, int value, String literal) {
        String spelling = codec.encodeToString(single(value));
        return spelling + "/" + decodeText(codec, literal);
    }

    private static String unsignedBytes(byte[] values) {
        StringJoiner result = new StringJoiner(",");
        for (byte value : values) {
            result.add(Integer.toString(Byte.toUnsignedInt(value)));
        }
        return result.toString();
    }

    private static String orderedPairs(Path transcript) throws Exception {
        byte[] digits = alphabet();
        Base16 codec = Base16.builder().setEncodeTable(digits.clone()).get();
        StringBuilder rows = new StringBuilder();
        int exact = 0;
        int other = 0;
        int rejected = 0;
        for (int value = 0; value < 256; value++) {
            byte[] wire = codec.encode(single(value));
            byte[] supplied = {digits[value / 16], digits[value % 16]};
            String readback;
            try {
                byte[] decoded = codec.decode(supplied);
                if (decoded.length == 1 && unsigned(decoded) == value) {
                    exact++;
                } else {
                    other++;
                }
                readback = decoded.length == 1 ? Integer.toString(unsigned(decoded))
                        : "length=" + decoded.length + "[" + unsignedBytes(decoded) + "]";
            } catch (IllegalArgumentException ex) {
                readback = ex.getClass() == IllegalArgumentException.class ? "IAE" : ex.getClass().getName();
                rejected++;
            }
            rows.append(value).append(':').append(unsignedBytes(wire)).append(':').append(readback).append('\n');
        }
        byte[] bytes = rows.toString().getBytes(StandardCharsets.US_ASCII);
        if (transcript != null) {
            Files.write(transcript, bytes);
        }
        String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        return exact + "/" + other + "/" + rejected + "/" + digest;
    }

    private static String membership() {
        Base16 codec = configured();
        StringJoiner result = new StringJoiner(",");
        for (int symbol : new int[] {255, 254, 'F', 239}) {
            result.add(Boolean.toString(codec.isInAlphabet((byte) symbol)));
        }
        return result.toString();
    }

    private static String replaceAndRead(byte[] replacement) {
        Base16.Builder builder = Base16.builder().setEncodeTable(alphabet());
        String setter = "accepted";
        try {
            builder.setEncodeTable(replacement);
        } catch (IllegalArgumentException ex) {
            if (ex.getClass() != IllegalArgumentException.class) {
                throw ex;
            }
            setter = "IAE";
        }
        return setter + "/" + unsigned(builder.get().decode(ascii("10")));
    }

    private static String invalidReplacements() {
        byte[] digits = alphabet();
        byte[] shortTable = Arrays.copyOf(digits, 15);
        byte[] longTable = Arrays.copyOf(digits, 17);
        longTable[16] = 'F';
        byte[] duplicate = digits.clone();
        duplicate[15] = duplicate[14];
        return String.join(",", replaceAndRead(shortTable), replaceAndRead(longTable), replaceAndRead(duplicate));
    }

    private static String defaultAfterNull() {
        Base16.Builder builder = Base16.builder().setEncodeTable(alphabet());
        builder.setEncodeTable((byte[]) null);
        Base16 reset;
        try {
            reset = builder.get();
        } catch (NullPointerException ex) {
            if (ex.getClass() != NullPointerException.class) {
                throw ex;
            }
            return "get/NullPointerException";
        }
        return spellingAndLiteral(reset, 255, "FF");
    }

    private static String codePoints(String text) {
        StringJoiner result = new StringJoiner(",");
        text.codePoints().forEach(point -> result.add(Integer.toString(point)));
        return result.toString();
    }

    private static String binaryText() {
        Base16 codec = configured();
        String first = codec.encodeToString(single(238));
        String second = codec.encodeToString(single(255));
        return codePoints(first) + "/" + codePoints(second) + "/" + decodeText(codec, second);
    }

    public static String observe(String[] args) throws Exception {
        return switch (args[0]) {
            case "configured-wire" -> wireLiteral(args[1]);
            case "default-uppercase" -> spellingAndLiteral(new Base16(), 47, "2F");
            case "ordered-pairs" -> orderedPairs(null);
            case "alphabet-membership" -> membership();
            case "lowercase-shortcut" -> spellingAndLiteral(Base16.builder().setLowerCase(true).get(), 175, "af");
            case "explicit-lowercase" -> spellingAndLiteral(Base16.builder().setEncodeTable(ascii("0123456789abcdef")).get(), 175, "af");
            case "invalid-replacements" -> invalidReplacements();
            case "null-reset" -> defaultAfterNull();
            case "binary-text" -> binaryText();
            default -> throw new IllegalArgumentException("Unknown history " + args[0]);
        };
    }

    public static void main(String[] args) throws Exception {
        // A separate replay retains the ordered readbacks for comparison with the registered digest.
        System.out.println(orderedPairs(Path.of(args[0])));
    }
}
