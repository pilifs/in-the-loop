import java.util.ArrayList;
import org.springframework.data.domain.Sort;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.query.Query;

public class PublicCaller {
    @Document(indexName = "books")
    public static class Book {
        @Field(name = "sort_author", type = FieldType.Object) Author sortAuthor;
        String title;
    }

    public static class Author {
        @Field(name = "sort_name", type = FieldType.Keyword) String sortName;
    }

    private static String read(Query query, boolean flags) {
        var orders = new ArrayList<String>();
        for (var order : query.getSort()) {
            String key = order.getProperty() + " " + order.getDirection();
            if (flags) key += " ignoreCase=" + order.isIgnoreCase() + " nulls=" + order.getNullHandling();
            orders.add(key);
        }
        return orders.toString();
    }

    public static String observe(String[] args) throws Exception {
        boolean twice = args[0].equals("twice");
        var converter = MappingFixture.converter();
        var query = Query.findAll();
        var orders = new ArrayList<Sort.Order>();
        for (int i = 1; i < args.length; i += 2) {
            var order = new Sort.Order(Sort.Direction.valueOf(args[i+1]), args[i]);
            if (twice && i == 1) order = order.ignoreCase().nullsLast();
            orders.add(order);
        }
        query.addSort(Sort.by(orders));
        converter.updateQuery(query, Book.class);
        String first = read(query, twice);
        if (!twice) return first;
        converter.updateQuery(query, Book.class);
        return first + " then " + read(query, true);
    }
}
