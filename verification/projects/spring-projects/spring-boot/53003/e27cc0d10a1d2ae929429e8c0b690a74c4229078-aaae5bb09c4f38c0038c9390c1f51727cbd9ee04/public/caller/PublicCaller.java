import java.net.URI;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;

import org.springframework.boot.mongodb.autoconfigure.MongoProperties;
import org.springframework.boot.mongodb.autoconfigure.PropertiesMongoConnectionDetails;

/**
 * Spring Boot #53003: the text of the MongoDB connection string that Boot builds from its properties.
 *
 * The details object is called directly, and the driver's ConnectionString gives back the text it was built from
 * next to the values it parsed. The two are kept apart, as examples/615-boot-compose-postgres-database keeps a JDBC
 * URL and what its driver read. No client is created and no connection is opened.
 */
public class PublicCaller {

    private static final String BASE = "mongodb://db.example/orders";

    private static MongoProperties properties() {
        MongoProperties properties = new MongoProperties();
        properties.setHost("db.example");
        properties.setDatabase("orders");
        return properties;
    }

    private static ConnectionString build(MongoProperties properties) {
        return new PropertiesMongoConnectionDetails(properties, null).getConnectionString();
    }

    /** The original text first, then the parsed values in the order the brief gives. */
    private static String read(ConnectionString connection) {
        String text = Recorder.scalar(connection.getConnectionString());
        String database = Recorder.scalar(connection.getDatabase());
        String hosts = Recorder.list(connection.getHosts());
        String replicaSet = Recorder.scalar(connection.getRequiredReplicaSetName());
        return "text " + text + "; database " + database + "; hosts " + hosts + "; required replica set " + replicaSet;
    }

    /** A reader that knows nothing of MongoDB: an empty query and an absent one are different answers. */
    private static String rawQuery(ConnectionString connection) {
        return Recorder.scalar(URI.create(connection.getConnectionString()).getRawQuery());
    }

    private static String captureThenClear(String replicaSet) {
        MongoProperties properties = properties();
        properties.setReplicaSetName(replicaSet);
        PropertiesMongoConnectionDetails details = new PropertiesMongoConnectionDetails(properties, null);
        ConnectionString first = details.getConnectionString();
        String firstRead = read(first);
        properties.setReplicaSetName(null);
        ConnectionString second = details.getConnectionString();
        String secondRead = read(second);
        return "A: " + firstRead + " | B after setReplicaSetName(null): " + secondRead + " | A read again is unchanged: "
                + firstRead.equals(read(first)) + " | raw query of A " + rawQuery(first) + ", of B " + rawQuery(second);
    }

    private static String authenticationDatabase(String username, String authenticationDatabase, String replicaSet) {
        MongoProperties properties = properties();
        properties.setUsername(username);
        properties.setAuthenticationDatabase(authenticationDatabase);
        properties.setReplicaSetName(replicaSet);
        ConnectionString connection = build(properties);
        return read(connection) + "; credential of " + Recorder.scalar(connection.getCredential().getUserName()) + " from "
                + Recorder.scalar(connection.getCredential().getSource()) + "; raw query " + rawQuery(connection);
    }

    private static MongoClientSettings settings(ConnectionString connection) {
        return MongoClientSettings.builder().applyConnectionString(connection).build();
    }

    private static String compared(ConnectionString connection, ConnectionString other) {
        return "same text " + connection.getConnectionString().equals(other.getConnectionString()) + ", equal driver objects "
                + connection.equals(other) + ", equal client settings " + settings(connection).equals(settings(other));
    }

    private static String driverEquality() {
        ConnectionString plain = new ConnectionString(BASE);
        MongoProperties named = properties();
        named.setReplicaSetName("rs0");
        return "without a replica set, against the text without a query: " + compared(build(properties()), plain)
                + " | with rs0, against the same: " + compared(build(named), plain);
    }

    /** Every combination of five replica set names, a user name or none, and an authentication database or none. */
    private static String sweep() {
        int inputs = 0;
        int asAssembled = 0;
        int nothingAfterMark = 0;
        int emptyFirstOption = 0;
        int parsedAsGiven = 0;
        List<String> other = new ArrayList<>();
        for (String name : Arrays.asList(null, "", "   ", "\t", "rs0")) {
            for (String username : Arrays.asList(null, "user")) {
                for (String source : Arrays.asList(null, "authdb")) {
                    inputs++;
                    MongoProperties properties = properties();
                    properties.setReplicaSetName(name);
                    properties.setUsername(username);
                    properties.setAuthenticationDatabase(source);
                    ConnectionString connection = build(properties);
                    // Assembled from the inputs with the JDK alone: a blank name is no name, and an
                    // authentication database counts when there is a user to authenticate.
                    String usable = (name == null || name.isBlank()) ? null : name;
                    List<String> options = new ArrayList<>();
                    if (usable != null) {
                        options.add("replicaSet=" + usable);
                    }
                    if (username != null && source != null) {
                        options.add("authSource=" + source);
                    }
                    String start = "mongodb://" + ((username != null) ? username + ":@" : "") + "db.example/orders";
                    String joined = String.join("&", options);
                    String expected = options.isEmpty() ? start : start + "?" + joined;
                    String text = connection.getConnectionString();
                    if (text.equals(expected)) {
                        asAssembled++;
                    }
                    else if (options.isEmpty() && text.equals(start + "?")) {
                        nothingAfterMark++;
                    }
                    else if (text.equals(start + "?&" + joined)) {
                        emptyFirstOption++;
                    }
                    else {
                        other.add(Recorder.text(text));
                    }
                    if ("orders".equals(connection.getDatabase()) && List.of("db.example").equals(connection.getHosts())
                            && java.util.Objects.equals(usable, connection.getRequiredReplicaSetName())) {
                        parsedAsGiven++;
                    }
                }
            }
        }
        return inputs + " inputs; text as assembled from them " + asAssembled + ", a question mark and nothing after it " + nothingAfterMark
                + ", an empty option before the first " + emptyFirstOption + ", anything else " + other
                + "; database, host and replica set parsed as given " + parsedAsGiven;
    }

    public static String observe(String[] args) {
        MongoProperties properties = properties();
        switch (args[0]) {
            case "replica set unset":
                return read(build(properties));
            case "replica set":
                properties.setReplicaSetName(args[1]);
                return read(build(properties));
            case "capture, clear, read both":
                return captureThenClear(args[1]);
            case "authentication database":
                return authenticationDatabase(args[1], args[2], (args.length > 3) ? args[3] : null);
            case "explicit uri":
                properties.setUri(args[1]);
                return read(build(properties));
            case "driver equality":
                return driverEquality();
            case "sweep":
                return sweep();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
