import java.util.Locale;
import org.springframework.data.elasticsearch.utils.geohash.Geohash;

public class PublicCaller {
    private static String consume(String hash, boolean comparePoint) {
        String text = Geohash.toLatLon(hash);
        String[] parts = text.split(",", -1);
        String observed = text + " | tokens=" + parts.length;
        if (parts.length != 2) return observed + ", rejected";
        double lat = Double.parseDouble(parts[0]);
        double lon = Double.parseDouble(parts[1]);
        observed += ", parsed=[" + lat + ", " + lon + "]";
        if (comparePoint) {
            var point = Geohash.toPoint(hash);
            observed += ", matchesPoint=" + (lat == point.getLat() && lon == point.getLon());
        }
        return observed;
    }

    public static String observe(String[] args) {
        Locale.Category category = Locale.Category.FORMAT;
        Locale saved = Locale.getDefault(category);
        String result;
        try {
            Locale.setDefault(category, switch (args[0]) {
                case "DE" -> Locale.GERMANY;
                case "US" -> Locale.US;
                default -> throw new IllegalArgumentException(args[0]);
            });
            result = consume(args[1], args[2].equals("point"));
        } finally {
            Locale.setDefault(category, saved);
        }
        return result + ", restored=" + saved.equals(Locale.getDefault(category));
    }
}
