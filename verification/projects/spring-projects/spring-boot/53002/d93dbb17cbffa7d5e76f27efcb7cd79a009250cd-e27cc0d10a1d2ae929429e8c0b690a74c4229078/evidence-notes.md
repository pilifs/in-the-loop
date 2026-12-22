# A projection's `toString()`, `hashCode()` and `equals` never return

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json) · [Executed class path](runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/runtime.json)

Spring Boot #53002 changes how the buildpack module's JSON projections treat an accessor that is nothing but its prefix. While reading the handler that it changes, this run saw a second branch in the same method: a call of a method that `Object` declares is answered by invoking that method on the proxy again. The run added row U44.5 and registered it before any measurement: on both revisions `toString()`, `hashCode()` and `equals` on a projection would return no value. They returned none. The pull request does not touch this branch, and the row says nothing against it.

## Reproduce U44.5

Use the pinned `buildpack/spring-boot-buildpack-platform` archive with the runtime class path that setup recorded for it, on Java 25. These are the essential steps of the registered caller.

```java
public interface Person {
    String getName();
}

public static class Document extends MappedObject {
    public Document(JsonNode node) {
        super(node, MethodHandles.lookup());
    }
    public static Document parse(String json) throws IOException {
        return of(json, Document::new);
    }
    public <T> T at(String expression, Class<T> type) {
        return valueAt(expression, type);
    }
}

Person person = Document.parse("{\"person\":{\"name\":\"Ada\"}}").at("/person", Person.class);
person.getName();      // Ada
person.toString();     // never returns a value
person.hashCode();     // never returns a value
person.equals(person); // never returns a value
```

The caller makes each of the three calls on a thread of its own with a 256 KB stack, so that the recursion ends early, and reads `getName()` afterwards on the main thread.

| Pin | `toString()` | `hashCode()` | `equals(itself)` | `getName()` afterwards |
|---|---|---|---|---|
| `d93dbb17cbff` (parent) | `NoClassDefFoundError`, root cause `StackOverflowError` | `NoClassDefFoundError`, root cause `StackOverflowError` | `NoClassDefFoundError`, root cause `StackOverflowError` | `Ada` |
| `e27cc0d10a1d` (landing) | `NoClassDefFoundError`, root cause `StackOverflowError` | `NoClassDefFoundError`, root cause `StackOverflowError` | `NoClassDefFoundError`, root cause `StackOverflowError` | `Ada` |

The row was predicted in part: that none of the three calls returns a value, and that `getName()` then returns `Ada`. The types in the table are what these two JVMs threw. They depend on which classes the JVM had loaded before the stack ran out, and no row predicts them.

Three rows bound this one, on the brief's interface with `get()`, `is()` and `getName()`.

| Row | Call | Parent | Landing |
|---|---|---|---|
| U44.3 · Control | `getName()` on an unused projection | `Ada` | The same |
| U44.1 | `get()` | `StringIndexOutOfBoundsException` | `IllegalStateException`: `Missing name` |
| U44.4 | `get()`, then `getName()` twice | The exception, then `Ada` twice | The exception, then `Ada` twice |

## Why both revisions behave this way

The handler is the same on both pins except for the one comparison that #53002 changes. Its `invoke` method [handles a method that `Object` declares by calling `method.invoke(proxy, args)`](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/json/MappedObject.java#L234-L236), where `proxy` is the projection itself. A JDK proxy sends `toString`, `hashCode` and `equals` to its handler, so that call arrives at the same statement again, and again, until the thread's stack is exhausted. The [parent has the same three lines](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/json/MappedObject.java#L234-L236). The result of the call is also not returned: if it came back, the method would go on and read a JSON property named after the method.

The statement has been there since the module was added, in commit `aa1954717cce` of 1 November 2019. A handler with that one branch and no Boot class, run on the same Temurin 25.0.5+8 before registration, behaved the same way: each call ended in `NoClassDefFoundError` for `java.lang.reflect.UndeclaredThrowableException`, a class the JVM first tried to initialize when the stack was already full, with `StackOverflowError` as its root cause.

## Whose obligation this is

The reading for a defect is short. Every Java object answers `toString()`, `hashCode()` and `equals`, and a proxy answers them through its handler. The handler has a branch for exactly these methods, so they were meant to work, and the branch cannot return. A projection cannot be logged, concatenated into a message, compared, or put into a `HashSet` or a `HashMap` as a key.

The strongest reading against calling it one is about reach, not about the code. Boot's own classes read their projections through accessors and, as far as this run read them, never call one of the three methods on a projection. `MappedObject` is a public class with a protected API, so an application can extend it, but it is a helper of the buildpack support and no documentation presents it as an extension point.

## Who can reach it

A caller needs a subclass of `MappedObject` of its own, or access to a projection that Boot's buildpack classes return, and then one of the three calls: a log statement, a string concatenation, a debugger that renders the object, or a collection that hashes it. No such caller was looked for and none is shown here. The observation ran on the two reconstructed 4.0.11-SNAPSHOT archives and on no released artifact.

## Upstream

A search of the issues and pull requests of spring-projects/spring-boot on 22 December 2026 for `MappedObject` with `StackOverflowError`, `toString` and `hashCode`, and for `MappedInvocationHandler`, found #53002 alone, which is this change. The default branch on that day has the same three lines, read and not run.
