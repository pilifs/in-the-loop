import com.google.gson.*;
import java.io.*;
import java.net.SocketTimeoutException;

public class PublicCaller {
    static class Marker {}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        int[] calls = {0};
        SocketTimeoutException sentinel = new SocketTimeoutException("fixture");
        JsonIOException callbackError = new JsonIOException(new IOException("callback"));
        Gson gson = new GsonBuilder().registerTypeAdapter(Marker.class, (JsonDeserializer<Marker>)(tree,type,context) -> {
            calls[0]++;
            if (q == 4) throw callbackError;
            return new Marker();
        }).create();
        Reader source = q == 3 ? new StringReader("[") : q == 4 ? new StringReader("1") : new Reader() {
            String prefix = q == 1 ? "{\"value\":" : "";
            public int read(char[] out,int off,int len) throws IOException {
                if (prefix.isEmpty()) throw sentinel;
                int size = Math.min(len,prefix.length());
                prefix.getChars(0,size,out,off);
                prefix = prefix.substring(size);
                return size;
            }
            public void close() {}
        };
        try { gson.getAdapter(Marker.class).fromJson(source); return "returned," + calls[0]; }
        catch (Exception e) {
            String kind = e == sentinel ? "sentinel" : e == callbackError ? "callback" :
                    e.getClass().getSimpleName() + "/" + (e.getCause() == sentinel ? "sentinel" : e.getCause().getClass().getSimpleName());
            return kind + "," + calls[0];
        }
    }
}
