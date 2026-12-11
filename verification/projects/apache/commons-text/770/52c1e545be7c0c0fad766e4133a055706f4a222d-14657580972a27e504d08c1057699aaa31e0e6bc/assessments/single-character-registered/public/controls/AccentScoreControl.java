import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.lang3.StringUtils;
import org.apache.commons.text.similarity.DamerauLevenshteinDistance;

public final class AccentScoreControl {
    private static String archiveDigest(Class<?> type) throws Exception {
        Path file = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(file)));
    }

    public static void main(String[] args) throws Exception {
        int selector = Integer.parseInt(args[0]);
        DamerauLevenshteinDistance distance = new DamerauLevenshteinDistance();
        System.out.printf("{\"input\":%d,\"predicate\":%b,\"accent\":%d,\"equalAscii\":%d,\"unequalAscii\":%d,"
                + "\"distinctAccentBoxes\":%b,\"origins\":{\"PublicCaller\":\"%s\",\"org.apache.commons.text.similarity.DamerauLevenshteinDistance\":\"%s\","
                + "\"org.apache.commons.lang3.StringUtils\":\"%s\"}}%n", selector, PublicCaller.accentScoreIsZero(selector),
                distance.apply("é", "é"), distance.apply("a", "a"), distance.apply("a", "b"),
                Character.valueOf('é') != Character.valueOf('é'), archiveDigest(PublicCaller.class),
                archiveDigest(DamerauLevenshteinDistance.class), archiveDigest(StringUtils.class));
    }
}
