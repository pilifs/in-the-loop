package sample.settings;

/** The nested settings object. Its {@code name} starts as the text 123456, as in the upstream fixture. */
public class Bar {

    private String name = "123456";

    public String getName() {
        return this.name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
