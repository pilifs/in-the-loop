/**
 * The 30 keys whose entry in a module's supplemental metadata gained a type in Spring Boot #52810, and what replaces each.
 *
 * Derived by comparing the 8 changed additional-spring-configuration-metadata.json files at the two pins by name. The entries
 * differ in the added type alone. The types are left out of this table: a history reads them from the built JARs.
 */
final class ChangedKeys {

    /** Owning module, deprecated key, replacement. */
    static final String[][] ALL = {
            { "activemq", "spring.activemq.pool.maximum-active-session-per-connection", "spring.activemq.pool.max-sessions-per-connection" },
            { "actuator-autoconfigure", "management.trace.http.enabled", "management.httpexchanges.recording.enabled" },
            { "actuator-autoconfigure", "management.trace.http.include", "management.httpexchanges.recording.include" },
            { "actuator-autoconfigure", "management.trace.include", "management.httpexchanges.recording.include" },
            { "artemis", "spring.artemis.pool.maximum-active-session-per-connection", "spring.artemis.pool.max-sessions-per-connection" },
            { "data-cassandra", "spring.data.cassandra.compression", "spring.cassandra.compression" },
            { "data-cassandra", "spring.data.cassandra.connection.connect-timeout", "spring.cassandra.connection.connect-timeout" },
            { "data-cassandra", "spring.data.cassandra.connection.init-query-timeout", "spring.cassandra.connection.init-query-timeout" },
            { "data-cassandra", "spring.data.cassandra.contact-points", "spring.cassandra.contact-points" },
            { "data-cassandra", "spring.data.cassandra.controlconnection.timeout", "spring.cassandra.controlconnection.timeout" },
            { "data-cassandra", "spring.data.cassandra.pool.heartbeat-interval", "spring.cassandra.pool.heartbeat-interval" },
            { "data-cassandra", "spring.data.cassandra.pool.idle-timeout", "spring.cassandra.pool.idle-timeout" },
            { "data-cassandra", "spring.data.cassandra.request.page-size", "spring.cassandra.request.page-size" },
            { "data-cassandra", "spring.data.cassandra.request.throttler.type", "spring.cassandra.request.throttler.type" },
            { "data-cassandra", "spring.data.cassandra.request.timeout", "spring.cassandra.request.timeout" },
            { "groovy-templates", "spring.groovy.template.configuration.auto-escape", "spring.groovy.template.auto-escape" },
            { "groovy-templates", "spring.groovy.template.configuration.auto-indent", "spring.groovy.template.auto-indent" },
            { "groovy-templates", "spring.groovy.template.configuration.auto-indent-string", "spring.groovy.template.auto-indent-string" },
            { "groovy-templates", "spring.groovy.template.configuration.auto-new-line", "spring.groovy.template.auto-new-line" },
            { "groovy-templates", "spring.groovy.template.configuration.base-template-class", "spring.groovy.template.base-template-class" },
            { "groovy-templates", "spring.groovy.template.configuration.cache-templates", "spring.groovy.template.cache" },
            { "groovy-templates", "spring.groovy.template.configuration.declaration-encoding", "spring.groovy.template.declaration-encoding" },
            { "groovy-templates", "spring.groovy.template.configuration.expand-empty-elements", "spring.groovy.template.expand-empty-elements" },
            { "groovy-templates", "spring.groovy.template.configuration.locale", "spring.groovy.template.locale" },
            { "groovy-templates", "spring.groovy.template.configuration.new-line-string", "spring.groovy.template.new-line-string" },
            { "groovy-templates", "spring.groovy.template.configuration.resource-loader-path", "spring.groovy.template.resource-loader-path" },
            { "groovy-templates", "spring.groovy.template.configuration.use-double-quotes", "spring.groovy.template.use-double-quotes" },
            { "liquibase", "spring.liquibase.labels", "spring.liquibase.label-filter" },
            { "reactor", "spring.reactor.stacktrace-mode.enabled", "spring.reactor.debug-agent.enabled" },
            { "web-server", "server.max-http-header-size", "server.max-http-request-header-size" } };

    private ChangedKeys() {
    }

}
