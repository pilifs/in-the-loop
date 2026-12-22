import org.springframework.boot.json.JsonWriter;
import org.springframework.boot.logging.structured.ElasticCommonSchemaProperties;
import org.springframework.boot.logging.structured.ElasticCommonSchemaProperties.Service;
import org.springframework.mock.env.MockEnvironment;

public class PublicCaller {
    /** The brief's scenario: the properties written by Boot's JsonWriter, as raw text and as an independent reading. */
    static String written(ElasticCommonSchemaProperties properties) {
        JsonWriter<ElasticCommonSchemaProperties> writer = JsonWriter.of(properties::jsonMembers);
        String json = writer.writeToString(properties);
        return "raw=" + Recorder.text(json) + " / " + JsonPaths.read(json);
    }

    static String direct(String name, String version, String environment, String nodeName) {
        return written(new ElasticCommonSchemaProperties(new Service(name, version, environment, nodeName)));
    }

    /** One whole ECS log line for the event "hold", as a log consumer receives it. */
    static String line(MockEnvironment environment) {
        return JsonPaths.read(EncodedEvent.encode("ecs", environment, EncodedEvent.event("hold", null)));
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "name-only":
                return direct("cart", null, null, null);
            case "nothing":
                return direct(null, null, null, null);
            case "all":
                return direct("cart", "2", "test", "west");
            case "bound-node": {
                MockEnvironment environment = new MockEnvironment()
                    .withProperty("logging.structured.ecs.service.node-name", "west");
                ElasticCommonSchemaProperties bound = ElasticCommonSchemaProperties.get(environment);
                return "bound=" + bound.service() + " / " + written(bound);
            }
            case "empty-strings":
                return direct("", "", "", "");
            case "ecs-line":
                return "no service property: " + line(new MockEnvironment()) + " || node name only: "
                        + line(new MockEnvironment().withProperty("logging.structured.ecs.service.node-name", "west"));
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
