# Spring Boot T01–T10 brief generation

The entries follow the submitted PRs. Each written row records an authoring-time source check and the observation still due on the two revisions.

| Pull request | State | Input checked, outcome and open question |
|---|---|---|
| spring-projects/spring-boot#49285 | written | Read both pinned converters and their ordered bold/red assertions. The old Log4j2 lookup consumes one string, while old Logback consumes the first parsed option. The landed Logback array call bypasses the existing one-element override. Layout reversal, resets and subclass dispatch remain runtime predictions. |
| spring-projects/spring-boot#50891 | written | Compared both settings implementations, the builder factory contract and the one-hour regression. Only the merge maps a bound timeout before applying the factory. Actual Binder readback and the custom factory override remain open. |
| spring-projects/spring-boot#49883 | written | Checked the three provider factory methods and the 4 s versus 1 min store fixtures. Each default gained the same type-based back-off. Direct unique lookup and reactive readback remain open. |
| spring-projects/spring-boot#51656 | written | Read the scoped SDK test, Boot’s 1.8.0-M1 dependency declaration, the builder at that tag and the two sides of tracing #1548. The managed builder lacks the later stored-baggage merge. The reversed start order, user-selected attributes and incoming SERVER span readback remain open. |
| spring-projects/spring-boot#51505 | written | Read Runner, archive Context, SbomCommand and the help fixtures. Unknown commands print help. The new reader copies the literal manifest entry and opens destination files without checking archive identity. Public archive readback and self-destination behavior remain unexecuted. |
| spring-projects/spring-boot#50194 | written | Checked non-null and null source fixtures, JUnit stack detection and the private-to-public temp helper. Only the root path addition shipped. File/Path identity, actual child creation and dispatch on an old-compiled subclass remain to be observed. |
| spring-projects/spring-boot#50119 | written | Read the shipped registration, public registry method, name predicate and mapped-node construction. The added repository alias is tag-independent, and an explicit service label wins. Public registry selection and mapped-port readback remain open. |
| spring-projects/spring-boot#34958 | written | Read the Boot prefix, adapter, public otlpConfig factory and pinned Micrometer 1.11.0-RC1 declaration. The old adapter inherits its default; the merged one reads the bound enum. Both property-source orders and consumer readback remain open. |
| spring-projects/spring-boot#50957 | written | Compared the property spelling, time unit, constructor checks and gate countdown with the fixture’s close-induced exception. A failed start leaves the latch armed, and 106752 days overflows a signed nanosecond count. Runtime call ordering, delayed cleanup and worker errors remain open. |
| spring-projects/spring-boot#50899 | not yet | Awaiting research and section. |
