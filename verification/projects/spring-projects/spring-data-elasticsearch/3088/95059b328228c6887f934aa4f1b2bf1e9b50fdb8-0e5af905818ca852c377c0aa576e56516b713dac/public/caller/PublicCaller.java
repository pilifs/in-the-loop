import java.util.ArrayList;
import org.springframework.data.elasticsearch.core.query.Criteria;

public class PublicCaller {
    private static Criteria branch(String value) {
        return new Criteria("third").exists().and(new Criteria("fourth").is(value));
    }

    private static String chain(Criteria branch) {
        var nodes = branch.getCriteriaChain();
        var names = nodes.stream().map(node -> node.getField().getName()).toList();
        var first = nodes.get(0).getQueryCriteriaEntries();
        var second = nodes.get(1).getQueryCriteriaEntries();
        var value = second.iterator().next();
        return names + " " + first.size() + "*" + first.iterator().next().getKey().name()
                + "/" + second.size() + "*" + value.getKey().name() + "=" + value.getValue();
    }

    public static String observe(String[] args) {
        Criteria a = branch(args[1]);
        if (args[0].equals("contains")) {
            var members = Criteria.or().subCriteria(a).getSubCriteria();
            boolean other = members.contains(branch("hi"));
            boolean matching = members.contains(branch("ciao"));
            return "contains=" + other + "/" + matching + ", kept=" + chain(members.iterator().next());
        }
        Criteria b = branch(args[2]);
        var members = Criteria.or().subCriteria(a).subCriteria(b).getSubCriteria();
        var retained = new ArrayList<String>();
        for (Criteria member : members) retained.add(chain(member));
        return "size=" + members.size() + ", kept=" + String.join(" | ", retained)
                + ", equals=" + a.equals(b) + "/" + b.equals(a) + ", hashContract=" + (a.hashCode() == b.hashCode() || !a.equals(b));
    }
}
