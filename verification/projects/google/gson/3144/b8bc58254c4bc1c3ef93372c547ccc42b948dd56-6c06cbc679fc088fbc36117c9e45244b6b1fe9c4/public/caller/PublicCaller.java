import com.google.gson.Gson;
import java.net.URI;
import java.net.URL;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Gson gson = new Gson();
        String in = q == 2 ? "null" : q == 3 ? "\"other\"" : "\"null\"";
        if (q == 4) {
            try { URL u = gson.fromJson(in, URL.class); return u == null ? "absent" : u.toString(); }
            catch (RuntimeException e) { return e.getClass().getSimpleName(); }
        }
        URI u = gson.fromJson(in, URI.class);
        return u == null ? "absent" : u.isAbsolute() + ":" + u.toString();
    }
}
