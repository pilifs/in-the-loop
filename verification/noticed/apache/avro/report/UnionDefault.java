import org.apache.avro.Schema;

public class UnionDefault {
    public static void main(String[] args) {
        String array = "{\"type\":\"array\",\"items\":\"int\"}";
        for (String union : new String[] {"[" + array + ",\"int\"]", "[\"int\"," + array + "]"}) {
            Schema schema = new Schema.Parser().parse(
                    "{\"type\":\"record\",\"name\":\"R\",\"fields\":[{\"name\":\"f\",\"type\":" + union + ",\"default\":[1]}]}");
            System.out.print("the default [1] of " + union + ": ");
            try {
                System.out.println(schema.getField("f").defaultVal());
            } catch (RuntimeException e) {
                System.out.println(e);
            }
        }
    }
}
