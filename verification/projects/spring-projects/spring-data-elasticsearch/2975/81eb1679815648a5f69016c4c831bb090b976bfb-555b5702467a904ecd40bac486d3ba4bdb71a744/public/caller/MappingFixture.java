import org.springframework.data.elasticsearch.core.convert.MappingElasticsearchConverter;
import org.springframework.data.elasticsearch.core.mapping.SimpleElasticsearchMappingContext;

final class MappingFixture {
    static MappingElasticsearchConverter converter() throws Exception {
        var context = new SimpleElasticsearchMappingContext();
        context.afterPropertiesSet();
        var converter = new MappingElasticsearchConverter(context);
        converter.afterPropertiesSet();
        return converter;
    }
}
