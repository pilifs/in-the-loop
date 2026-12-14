import java.io.StringReader;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import org.springframework.util.xml.StaxUtils;

public class PublicCaller {
    private static String require(XMLStreamReader reader, int type, String uri, String name) {
        String outcome;
        try {
            reader.require(type, uri, name);
            outcome = "ok";
        } catch (XMLStreamException error) {
            Throwable cause = error.getCause();
            outcome = error.getClass().getName()
                    + " cause=" + (cause == null ? "none" : cause.getClass().getName());
        }
        return outcome + " event=" + reader.getEventType() + " name=" + reader.getName();
    }

    public static String observe(String[] args) throws Exception {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        var input = new StringReader("<p:item xmlns:p=\"urn:a\"/>");
        var reader = StaxUtils.createEventStreamReader(factory.createXMLEventReader(input));
        try {
            if (reader.nextTag() != XMLStreamReader.START_ELEMENT) {
                throw new IllegalStateException("missing start tag");
            }
            String result;
            if (args[0].equals("4")) {
                if (reader.nextTag() != XMLStreamReader.END_ELEMENT) {
                    throw new IllegalStateException("missing end tag");
                }
                result = require(reader, XMLStreamReader.END_ELEMENT, "urn:a", "other")
                        + " retry=" + require(reader, XMLStreamReader.END_ELEMENT, "urn:a", "item");
            } else {
                String uri = switch (args[0]) {
                    case "1" -> "urn:b";
                    case "2" -> null;
                    case "3" -> "urn:a";
                    default -> throw new IllegalArgumentException(args[0]);
                };
                result = require(reader, XMLStreamReader.START_ELEMENT, uri, "item");
            }
            return result + " factory=" + factory.getClass().getName();
        } finally {
            reader.close();
        }
    }
}
