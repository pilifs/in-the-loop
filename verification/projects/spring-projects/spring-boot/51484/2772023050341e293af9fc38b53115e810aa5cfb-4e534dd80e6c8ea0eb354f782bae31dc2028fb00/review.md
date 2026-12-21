# Proof Workflow review

Spring Boot #51484 · Reuse Boot’s message settings with a custom message source

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U11.1 to U11.4 are the brief’s. Rows U11.5 to U11.6 were added by this run and registered with them, before any measurement. The observations are of MessageSourceAutoConfiguration on the two pinned core/spring-boot-autoconfigure archives (4.2.0-SNAPSHOT) with Spring Framework 7.1.0-M1 and Temurin 25.0.5+8, through ApplicationContextRunner with one class loader and resource root for each history. The parent has no ResourceBasedMessageSourceConfigurer type, so its side records the path it does support: the application’s source as supplied. A configurer bean of the application’s own, XML bundles, reloading and locales other than the root are outside them.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |
| documentation | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `277202305034`.** The original JVM observation was `{"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null"}`.

**Landed revision `4e534dd80e6c`.** The original JVM observation was `{"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=present beans=1 configure=applied / greeting=String(5)=Alpha"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/2772023050341e293af9fc38b53115e810aa5cfb...4e534dd80e6c8ea0eb354f782bae31dc2028fb00) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51484) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U11.1

Parent lacks the configurer and the untouched source throws `NoSuchMessageException` → merge provides one configurer and returns `Alpha`. The supplied source remains installed on both.

Look up `greeting` with `proof/a,proof/b`.

Issue #20791 asks to opt a custom source into Boot’s settings. The first bundle supplies `Alpha` for this key.

Falsifier — The merge replaces the bean, offers no configurer or returns anything other than `Alpha`.

Alternative implementation — The merge replaces the bean, offers no configurer or returns anything other than `Alpha`.

Distinguishing public observation — Look up `greeting` with `proof/a,proof/b`. Parent lacks the configurer and the untouched source throws `NoSuchMessageException` → merge provides one configurer and returns `Alpha`. The supplied source remains installed on both.

Independent control — U11.3 — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=present beans=1 configure=applied / greeting=String(5)=Alpha"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

### Variation · U11.2

Parent still lacks the configurer and throws → merge returns `Bravo`.

Reverse only the basename order to `proof/b,proof/a` in a new context.

The first matching basename wins when both resources define a key. Reversing precedence changes that winner.

Falsifier — The merged lookup still returns `Alpha` or fails to resolve the key.

Alternative implementation — The merged lookup still returns `Alpha` or fails to resolve the key.

Distinguishing public observation — Reverse only the basename order to `proof/b,proof/a` in a new context. Parent still lacks the configurer and throws → merge returns `Bravo`.

Independent control — U11.3 — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/b,proof/a / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/b,proof/a / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=present beans=1 configure=applied / greeting=String(5)=Bravo"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

### Control · U11.3

Both expose a `ResourceBundleMessageSource` and return `Alpha`.

Omit the user source and let Boot create the default with the original basename order. Read `greeting`.

Both properties files are available to the standard loader and the first defines the selected text.

Falsifier — The default source disappears or resolves `Bravo` on either revision.

Alternative implementation — The default source disappears or resolves `Bravo` on either revision.

Distinguishing public observation — Omit the user source and let Boot create the default with the original basename order. Read `greeting`. Both expose a `ResourceBundleMessageSource` and return `Alpha`.

Independent control — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / greeting=String(5)=Alpha"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ResourceBundleMessageSource bundleSource=true / greeting=String(5)=Alpha"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

### Challenge · U11.4

Parent throws `NoSuchMessageException` → merge returns the literal `unlisted`.

In the original custom context, follow `greeting` with `getMessage("unlisted", null, Locale.ROOT)`.

Neither file contains this key. The explicitly enabled code-as-default policy is independent of bundle selection.

Falsifier — The merge resolves ordinary messages but still throws for a missing key.

Alternative implementation — The configurer could apply the basenames and leave the other settings behind: ordinary messages would then resolve while a missing code still throws.

Distinguishing public observation — Record the class of the bean named messageSource and whether it is the instance the application supplied, check that both bundle files resolve through the source’s own resource loader, say whether the configurer type exists, how many beans of it the context holds and whether its configure call was made, and then read each code in order through the context with Locale.ROOT and no default.

Independent control — U11.3 — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null / unlisted=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=present beans=1 configure=applied / greeting=String(5)=Alpha / unlisted=String(8)=unlisted"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

### Challenge · U11.5

Both throw `NoSuchMessageException` for both codes. The parent has no configurer type. The merge holds one configurer bean, and the supplied source is still the one installed.

Keep the custom context and the original basename order, and make no `configure` call. Read `greeting`, then `unlisted`.

The configurer is something the application calls. Boot backs off from a message source the application supplies, and nothing else gives that source its basenames.

Falsifier — The merged lookup returns `Alpha` or the literal `unlisted` without the call.

Alternative implementation — The merge could apply `spring.messages` to any resource-based source it finds in the context. The rows that call the configurer would pass either way, and the opt-in would be none.

Distinguishing public observation — Keep the custom context and the original basename order, and make no `configure` call. Read `greeting`, then `unlisted`. Both throw `NoSuchMessageException` for both codes. The parent has no configurer type. The merge holds one configurer bean, and the supplied source is still the one installed.

Independent control — U11.3 — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null / unlisted=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/a,proof/b / messageSource=org.springframework.context.support.ReloadableResourceBundleMessageSource bundleSource=false supplied=true / resolves: a=true b=true / configurer: type=present beans=1 configure=not-called / greeting=threw org.springframework.context.NoSuchMessageException cause=null / unlisted=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

### Variation · U11.6

Both leave the context’s default `DelegatingMessageSource` in place and throw `NoSuchMessageException`. The parent has no configurer type. The merge still holds one configurer bean.

Supply no source and set `spring.messages.basename=proof/none`, which names no file. Read `greeting`.

Boot installs its bundle source only where a basename finds a resource. The configurer has no such condition: an application whose own source loads from elsewhere still has to find it.

Falsifier — Either revision installs a bundle source, or the merge offers no configurer when no bundle is found.

Alternative implementation — The configurer could have kept the bundle condition of the class it was moved out of: an application with its own source and no file under the configured basename would then find nothing to call.

Distinguishing public observation — Supply no source and set `spring.messages.basename=proof/none`, which names no file. Read `greeting`. Both leave the context’s default `DelegatingMessageSource` in place and throw `NoSuchMessageException`. The parent has no configurer type. The merge still holds one configurer bean.

Independent control — U11.3 — Both properties files are available to the standard loader and the first defines the selected text.

Independent control — U11.3

- **parent** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/none / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / configurer: type=absent / greeting=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)
- **fix** · finite original JVM · matched. {"return": "defaultLocale=de_DE / files: proof/a.properties(15)=67 72 65 65 74 69 6E 67 3D 41 6C 70 68 61 0A; proof/b.properties(15)=67 72 65 65 74 69 6E 67 3D 42 72 61 76 6F 0A / basename=proof/none / messageSource=org.springframework.context.support.DelegatingMessageSource bundleSource=false / configurer: type=present beans=1 configure=not-called / greeting=threw org.springframework.context.NoSuchMessageException cause=null"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/observations.json)

## Preservation and coverage

Registered controls include U11.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-135850-boot-u11-u15-message-u11-a465e2f6` job specification](../../../../../jobs/2026/12/21/20261221-135850-boot-u11-u15-message-u11-a465e2f6.json)

[Execution record and original classpath](runs/20261221-135850-boot-u11-u15-message-u11-a465e2f6/execution.json)

The resource root, class loader and ApplicationContextRunner call of examples/595-boot-indexed-message-bundles/caller/PublicCaller.java (as of 6b3d80f838e6) are kept. An application-owned source, two basenames that both define the key and a second lookup of a missing key are new (EW-1 to EW-3). No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U11 to U15 (EW-1 to EW-3 of the brief); each pair compiles its own copy. MessageContexts.java, the auto-configuration harness, is new and byte-identical in U11 and U12 (EW-1). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
