package sample.settings;

import org.springframework.aop.TargetSource;

/**
 * A target source whose target the application can replace, and which counts how often a target is obtained and
 * handed back. The counters have no getter, so they are no property of this object.
 */
public class Swappable implements TargetSource {

    private Foo current;

    private int obtained;

    private int released;

    public Swappable(Foo first) {
        this.current = first;
    }

    public void swap(Foo next) {
        this.current = next;
    }

    public String countsThenReset() {
        String counts = "obtained " + this.obtained + ", released " + this.released;
        this.obtained = 0;
        this.released = 0;
        return counts;
    }

    @Override
    public Class<?> getTargetClass() {
        return Foo.class;
    }

    @Override
    public boolean isStatic() {
        return false;
    }

    @Override
    public Object getTarget() {
        this.obtained++;
        return this.current;
    }

    @Override
    public void releaseTarget(Object target) {
        this.released++;
    }
}
