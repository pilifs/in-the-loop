# Proof Workflow review

https://github.com/spring-projects/spring-framework/pull/37849

Checking provider origins in 20261214-155830-spring-02-web-observ-w03-62a07b2c stopped at io.micrometer.common.KeyValues (Micrometer Commons, index 79). The publisher reported “the observed public provider is not the setup-bound original”. The JVM had checked both the Spring providers and this dependency against their registered positions.
