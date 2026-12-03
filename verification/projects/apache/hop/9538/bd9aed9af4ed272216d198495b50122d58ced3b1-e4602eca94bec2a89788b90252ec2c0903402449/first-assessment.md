# First assessment

Restore deprecated ValueMetaBase(String, int) constructor for binary compatibility

Parent `bd9aed9af4ed272216d198495b50122d58ced3b1` and landed `e4602eca94bec2a89788b90252ec2c0903402449`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `original-jvm`.
- What does the change to unresolved mean for unknown? Consumer: unknown. Method: `unknown`.

## Guided registration

The same external client invoking ValueMetaBase(String,int) fails access on the parent and returns the specified name and type on landed.

A non-subclass client in a different package, TYPE_STRING and a fixed field name. Compile once against landed, hash the external class, observe invocation and class origin in each original JVM.

Independent control. The public value-meta factory creates a named string field on both pins.

Falsifier. Different caller bytes, another linkage outcome, a wrong field or a failed factory control.

Evidence ceiling. One binary client and the measured factory startup.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
