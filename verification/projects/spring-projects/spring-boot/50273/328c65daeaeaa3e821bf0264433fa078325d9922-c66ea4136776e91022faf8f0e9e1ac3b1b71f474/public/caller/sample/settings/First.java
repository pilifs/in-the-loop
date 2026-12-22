package sample.settings;

import org.springframework.boot.context.properties.ConfigurationProperties;

/** One of three settings beans registered in the order first, second, third. */
@ConfigurationProperties("first")
public class First {

    private String name = "first";

    public String getName() {
        return this.name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
