import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.MessageDigest;
import org.json.JSONObject;
import org.json.JSONPointer;

public final class MemberSelectionControl {
    private static String origin(Class<?> type) throws Exception {
        byte[] archive = Files.readAllBytes(Paths.get(type.getProtectionDomain().getCodeSource().getLocation().toURI()));
        StringBuilder hex = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(archive)) {
            hex.append(String.format("%02x", b & 255));
        }
        return hex.toString();
    }

    public static void main(String[] args) throws Exception {
        for (String arg : args) {
            int history = Integer.parseInt(arg);
            JSONObject doc = new JSONObject().put("~1", "literal").put("/", "slash").put("stable", "ordinary");
            JSONObject origins = new JSONObject().put("PublicCaller", origin(PublicCaller.class))
                    .put("org.json.JSONPointer", origin(JSONPointer.class));
            System.out.println(new JSONObject().put("input", history).put("predicate", PublicCaller.selectsLiteral(history))
                    .put("selected", doc.query("/~01")).put("literal", doc.getString("~1")).put("alias", doc.getString("/"))
                    .put("ordinary", doc.query("/stable")).put("ordinaryGetter", doc.getString("stable"))
                    .put("origins", origins).toString());
        }
    }
}
