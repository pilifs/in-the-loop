package campaign;

import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.boot.autoconfigure.service.connection.ConnectionDetailsFactories;
import org.springframework.boot.docker.compose.core.*;
import org.springframework.boot.docker.compose.service.connection.DockerComposeConnectionSource;
import org.springframework.boot.elasticsearch.autoconfigure.ElasticsearchConnectionDetails;
import org.springframework.core.env.StandardEnvironment;
import static org.mockito.Mockito.*;

public class PublicCaller {
    public static void observe(int id) {
        var service = mock(RunningService.class);
        var ports = mock(ConnectionPorts.class);
        when(ports.get(9200)).thenReturn(19200);
        when(service.ports()).thenReturn(ports);
        when(service.host()).thenReturn("es.test");
        String image = id == 3 ? "docker.io/library/elasticsearch:9.0.0" :
                "docker.elastic.co/elasticsearch/elasticsearch:" + (id == 2 ? "9.0.1" : "9.0.0");
        when(service.image()).thenReturn(ImageReference.of(image));
        when(service.labels()).thenReturn(id == 4 ? Map.of("org.springframework.boot.service-connection", "unrelated") : Map.of());
        when(service.env()).thenReturn(Map.of());
        var source = mock(DockerComposeConnectionSource.class);
        when(source.getRunningService()).thenReturn(service);
        when(source.getEnvironment()).thenReturn(new StandardEnvironment());
        var factories = new ConnectionDetailsFactories(PublicCaller.class.getClassLoader());
        var result = (ElasticsearchConnectionDetails) factories.getConnectionDetails(source, false).get(ElasticsearchConnectionDetails.class);
        if (result == null) { Evidence.field("nodes", "absent"); return; }
        Evidence.field("count", result.getNodes().size());
        Evidence.field("nodes", result.getNodes().stream().map(n -> String.join(",", n.hostname(), String.valueOf(n.port()),
                n.protocol().name(), String.valueOf(n.username()), String.valueOf(n.password()))).collect(Collectors.joining("|")));
    }
}
