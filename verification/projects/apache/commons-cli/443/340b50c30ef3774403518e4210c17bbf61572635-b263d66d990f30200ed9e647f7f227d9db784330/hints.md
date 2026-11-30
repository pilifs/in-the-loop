# Commons CLI help formatting

For the root Commons CLI module on revisions exposing `HelpFormatter.builder().setShowSince(true)`, print through the public `PrintWriter` overload into a `StringWriter`. Flush it and read the version offset in the actual option row as well as the offset of the header. Keep a long option that already clears the width of “Options” as a preservation control. This caller exercised the original formatter loaded from each side's JAR. [Caller](public/caller/PublicCaller.java) · [Paired observations](review.md)

Both tested revisions compiled with JDK 21 targeting Java 8, using all original production sources and resources. The deterministic test archives omit Maven release packaging. A subsequent PR should check its production dependencies and rebind the caller on its own two JARs. [Setup evidence](handoff.json)
