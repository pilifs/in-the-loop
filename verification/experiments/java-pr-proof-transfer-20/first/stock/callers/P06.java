import java.nio.file.Path;
import java.nio.file.Paths;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class P06 {
    private static Element direct(Element parent, String name) {
        for (Node child = parent.getFirstChild(); child != null; child = child.getNextSibling()) {
            if (child instanceof Element && name.equals(child.getNodeName())) {
                return (Element) child;
            }
        }
        throw new IllegalArgumentException("Missing POM element " + name);
    }

    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args.length == 0 ? "." : args[0]);
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        Element project = factory.newDocumentBuilder().parse(root.resolve("pom.xml").toFile()).getDocumentElement();
        Element dependencies = direct(project, "dependencies");
        boolean langFound = false;
        boolean ioFound = false;
        for (Node node = dependencies.getFirstChild(); node != null; node = node.getNextSibling()) {
            if (!(node instanceof Element) || !"dependency".equals(node.getNodeName())) {
                continue;
            }
            Element dep = (Element) node;
            String group = direct(dep, "groupId").getTextContent().trim();
            String artifact = direct(dep, "artifactId").getTextContent().trim();
            if (("org.apache.commons".equals(group) && "commons-lang3".equals(artifact))
                    || ("commons-io".equals(group) && "commons-io".equals(artifact))) {
                System.out.println(artifact + "_version=" + direct(dep, "version").getTextContent().trim());
                System.out.println(artifact + "_scope=" + direct(dep, "scope").getTextContent().trim());
                langFound |= "commons-lang3".equals(artifact);
                ioFound |= "commons-io".equals(artifact);
            }
        }
        if (!langFound || !ioFound) {
            throw new IllegalStateException("A registered dependency declaration is absent");
        }
    }
}
