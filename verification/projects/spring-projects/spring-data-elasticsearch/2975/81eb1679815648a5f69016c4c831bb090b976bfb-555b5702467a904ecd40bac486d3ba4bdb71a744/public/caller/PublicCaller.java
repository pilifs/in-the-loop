import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;
import org.springframework.data.elasticsearch.core.index.MappingBuilder;

public class PublicCaller {
    @Document(indexName = "books")
    public static class Excluded {
        @MultiField(mainField = @Field(name = "display", type = FieldType.Text, excludeFromSource = true),
                otherFields = @InnerField(suffix = "keyword", type = FieldType.Keyword))
        String label;
    }

    @Document(indexName = "books")
    public static class Included {
        @MultiField(mainField = @Field(name = "display", type = FieldType.Text, excludeFromSource = false),
                otherFields = @InnerField(suffix = "keyword", type = FieldType.Keyword))
        String label;
    }

    @Document(indexName = "books")
    public static class Plain {
        @Field(name = "display", type = FieldType.Text, excludeFromSource = true)
        String label;
    }

    public static String observe(String[] args) throws Exception {
        var builder = new MappingBuilder(MappingFixture.converter());
        Class<?> model = switch (args[0]) {
            case "exclude", "index" -> Excluded.class;
            case "include" -> Included.class;
            case "plain" -> Plain.class;
            default -> throw new IllegalArgumentException(args[0]);
        };
        var tree = new ObjectMapper().readTree(builder.buildPropertyMapping(model));
        var excludes = tree.at("/_source/excludes");
        String result = "excludes=" + (excludes.isMissingNode() ? "absent" : excludes.toString());
        if (args[0].equals("index")) {
            var property = tree.at("/properties/display");
            result += ", type=" + property.path("type") + ", child=" + property.at("/fields/keyword/type");
        }
        return result;
    }
}
