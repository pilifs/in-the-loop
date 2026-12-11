import java.io.InputStream;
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

    private static String callerMemberDigest(String path) throws Exception {
        try (InputStream member = PublicCaller.class.getResourceAsStream("/" + path)) {
            if (member == null) {
                throw new IllegalStateException("Missing caller class " + path);
            }
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(member.readAllBytes()));
        }
    }

    public static void main(String[] args) throws Exception {
        int selector = Integer.parseInt(args[0]);
        DamerauLevenshteinDistance distance = new DamerauLevenshteinDistance();
        System.out.printf("{\"input\":%d,\"predicate\":%b,\"accent\":%d,\"equalAscii\":%d,\"unequalAscii\":%d,"
                + "\"callerClasses\":{\"PublicCaller.class\":\"%s\",\"PublicCaller$Singleton.class\":\"%s\","
                + "\"org/apache/commons/text/similarity/PackagedDistanceCases.class\":\"%s\"},\"distinctAccentBoxes\":%b,\"origins\":{\"PublicCaller\":\"%s\",\"org.apache.commons.text.similarity.DamerauLevenshteinDistance\":\"%s\","
                + "\"org.apache.commons.lang3.StringUtils\":\"%s\"}}%n", selector, PublicCaller.accentScoreIsZero(selector),
                distance.apply("é", "é"), distance.apply("a", "a"), distance.apply("a", "b"),
                callerMemberDigest("PublicCaller.class"), callerMemberDigest("PublicCaller$Singleton.class"),
                callerMemberDigest("org/apache/commons/text/similarity/PackagedDistanceCases.class"),
                Character.valueOf('é') != Character.valueOf('é'), archiveDigest(PublicCaller.class),
                archiveDigest(DamerauLevenshteinDistance.class), archiveDigest(StringUtils.class));
    }
}
