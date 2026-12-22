package sample.settings;

import org.springframework.aop.TargetSource;

/** A target source that knows its target's class and cannot hand the target out, as in the upstream regression. */
public class Unresolvable implements TargetSource {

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
        throw new IllegalStateException("no target");
    }
}
