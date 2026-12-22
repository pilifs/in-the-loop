package sample.settings;

/**
 * The application's settings object of the brief: two writable properties, {@code name} and {@code bar}. It is in a
 * named package, as an application's class is: the report includes a property without a setter when its type is in the
 * bean's own package, and in the unnamed package every primitive type would count as such.
 */
public class Foo {

    private String name = "unset";

    private Bar bar = new Bar();

    public String getName() {
        return this.name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Bar getBar() {
        return this.bar;
    }

    public void setBar(Bar bar) {
        this.bar = bar;
    }
}
