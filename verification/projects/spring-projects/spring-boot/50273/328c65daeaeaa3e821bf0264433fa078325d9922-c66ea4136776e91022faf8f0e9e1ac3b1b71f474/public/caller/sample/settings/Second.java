package sample.settings;

import org.springframework.boot.context.properties.ConfigurationProperties;

/** One of three settings beans registered in the order first, second, third. */
@ConfigurationProperties("second")
public class Second {

    private String name = "second";

    public String getName() {
        return this.name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
