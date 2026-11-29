## Preservation review

- Allowed differences none recorded explicitly.
- Public entries [0 of 22 in scope](#entries), [22 outside](#entries).
- [6 of 6 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 6 have none.
- Localized methods by provider [6 unknown](#bytecode).
- [8 effective changed classes](#changedClasses), [4 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 22 ranked entries.
- First missing public check [org.apache.logging.log4j.core.appender.rolling.PatternProcessor#\<init\>(Ljava/lang/String;)V](#entry-f7ab0a2a5deb2f5b59d2f8dd). choose a public receiver, input and readback.

<a id="claims"></a>
### Claims and observations


<a id="entries"></a>
### Public entries

<a id="entry-f7ab0a2a5deb2f5b59d2f8dd"></a>
- `org.apache.logging.log4j.core.appender.rolling.PatternProcessor#<init>(Ljava/lang/String;)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-704cb26f2d31edfbd6e412b8"></a>
- `org.apache.logging.log4j.core.appender.rolling.PatternProcessor#getNextTime(JIZ)J` · outside scope. choose a public receiver, input and readback.

<a id="entry-0d8a0f1df3d33432661e0471"></a>
- `org.apache.logging.log4j.core.pattern.DatePatternConverter#getTimeZone()Ljava/util/TimeZone;` · outside scope. choose a public receiver, input and readback.

<a id="entry-aeebadcdc6422651fd630f7a"></a>
- `org.apache.logging.log4j.core.appender.rolling.PatternProcessor#<init>(Ljava/lang/String;Lorg/apache/logging/log4j/core/appender/rolling/PatternProcessor;)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-1d747253af82e7c88a4e7f6a"></a>
- `org.apache.logging.log4j.core.appender.rolling.TimeBasedTriggeringPolicy#initialize(Lorg/apache/logging/log4j/core/appender/rolling/RollingFileManager;)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-df4b29c9c04fd31f110386e0"></a>
- `org.apache.logging.log4j.core.appender.rolling.TimeBasedTriggeringPolicy#isTriggeringEvent(Lorg/apache/logging/log4j/core/LogEvent;)Z` · outside scope. choose a public receiver, input and readback.

<a id="entry-bc172924531458f7349c9206"></a>
- `org.apache.logging.log4j.core.appender.rolling.DefaultRolloverStrategy$Builder#build()Lorg/apache/logging/log4j/core/appender/rolling/DefaultRolloverStrategy;` · outside scope. choose a public receiver, input and readback.

<a id="entry-aaf88fb48d2b2346f18b5886"></a>
- `org.apache.logging.log4j.core.appender.rolling.DirectWriteRolloverStrategy$Builder#build()Lorg/apache/logging/log4j/core/appender/rolling/DirectWriteRolloverStrategy;` · outside scope. choose a public receiver, input and readback.

<a id="entry-3ad49b4a135e4fafaf582cd4"></a>
- `org.apache.logging.log4j.core.appender.rolling.RollingFileManager#updateData(Ljava/lang/Object;)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-74fce20e7e11891c3c898dec"></a>
- `org.apache.logging.log4j.core.appender.rolling.RollingRandomAccessFileManager#<init>(Lorg/apache/logging/log4j/core/LoggerContext;Ljava/io/RandomAccessFile;Ljava/lang/String;Ljava/lang/String;Ljava/io/OutputStream;ZZIJJLorg/apache/logging/log4j/core/appender/rolling/TriggeringPolicy;Lorg/apache/logging/log4j/core/appender/rolling/RolloverStrategy;Ljava/lang/String;Lorg/apache/logging/log4j/core/Layout;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Z)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-a053dc8d75df27e307ac61f2"></a>
- `org.apache.logging.log4j.core.appender.rolling.RollingRandomAccessFileManager#updateData(Ljava/lang/Object;)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-04531a9de916a4b485ea4c37"></a>
- `org.apache.logging.log4j.core.appender.RollingFileAppender$Builder#build()Lorg/apache/logging/log4j/core/appender/RollingFileAppender;` · outside scope. choose a public receiver, input and readback.

<a id="entry-b61be430da87ab490a4d3406"></a>
- `org.apache.logging.log4j.core.appender.RollingRandomAccessFileAppender$Builder#build()Lorg/apache/logging/log4j/core/appender/RollingRandomAccessFileAppender;` · outside scope. choose a public receiver, input and readback.

<a id="entry-a716791a29a23f7672e30b88"></a>
- `org.apache.logging.log4j.core.appender.rolling.DefaultRolloverStrategy#createStrategy(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;[Lorg/apache/logging/log4j/core/appender/rolling/action/Action;ZLorg/apache/logging/log4j/core/config/Configuration;)Lorg/apache/logging/log4j/core/appender/rolling/DefaultRolloverStrategy;` · outside scope. choose a public receiver, input and readback.

<a id="entry-0c728f6e9d3d4d51880f4173"></a>
- `org.apache.logging.log4j.core.appender.rolling.DefaultRolloverStrategy$Builder#build()Ljava/lang/Object;` · outside scope. choose a public receiver, input and readback.

<a id="entry-b7e9466ddf768bb8c9d220bc"></a>
- `org.apache.logging.log4j.core.appender.rolling.DirectWriteRolloverStrategy#createStrategy(Ljava/lang/String;Ljava/lang/String;[Lorg/apache/logging/log4j/core/appender/rolling/action/Action;ZLorg/apache/logging/log4j/core/config/Configuration;)Lorg/apache/logging/log4j/core/appender/rolling/DirectWriteRolloverStrategy;` · outside scope. choose a public receiver, input and readback.

<a id="entry-25d84afece896f3b76f5aadf"></a>
- `org.apache.logging.log4j.core.appender.rolling.DirectWriteRolloverStrategy$Builder#build()Ljava/lang/Object;` · outside scope. choose a public receiver, input and readback.

<a id="entry-6567024011c96f39f7fd61e9"></a>
- `org.apache.logging.log4j.core.appender.rolling.RollingRandomAccessFileManager#<init>(Lorg/apache/logging/log4j/core/LoggerContext;Ljava/io/RandomAccessFile;Ljava/lang/String;Ljava/lang/String;Ljava/io/OutputStream;ZZIJJLorg/apache/logging/log4j/core/appender/rolling/TriggeringPolicy;Lorg/apache/logging/log4j/core/appender/rolling/RolloverStrategy;Ljava/lang/String;Lorg/apache/logging/log4j/core/Layout;Z)V` · outside scope. choose a public receiver, input and readback.

<a id="entry-aebdcc5584574d20f4355cf3"></a>
- `org.apache.logging.log4j.core.appender.RollingFileAppender#createAppender(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lorg/apache/logging/log4j/core/appender/rolling/TriggeringPolicy;Lorg/apache/logging/log4j/core/appender/rolling/RolloverStrategy;Lorg/apache/logging/log4j/core/Layout;Lorg/apache/logging/log4j/core/Filter;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lorg/apache/logging/log4j/core/config/Configuration;)Lorg/apache/logging/log4j/core/appender/RollingFileAppender;` · outside scope. choose a public receiver, input and readback.

<a id="entry-0d23fa8e2b0ff78b279837ed"></a>
- `org.apache.logging.log4j.core.appender.RollingFileAppender$Builder#build()Ljava/lang/Object;` · outside scope. choose a public receiver, input and readback.

<a id="entry-9665fddffa1d9ec5d2751c6e"></a>
- `org.apache.logging.log4j.core.appender.RollingRandomAccessFileAppender#createAppender(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lorg/apache/logging/log4j/core/appender/rolling/TriggeringPolicy;Lorg/apache/logging/log4j/core/appender/rolling/RolloverStrategy;Lorg/apache/logging/log4j/core/Layout;Lorg/apache/logging/log4j/core/Filter;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lorg/apache/logging/log4j/core/config/Configuration;)Lorg/apache/logging/log4j/core/appender/RollingRandomAccessFileAppender;` · outside scope. choose a public receiver, input and readback.

<a id="entry-afffeb7f63473b8a719a07f0"></a>
- `org.apache.logging.log4j.core.appender.RollingRandomAccessFileAppender$Builder#build()Ljava/lang/Object;` · outside scope. choose a public receiver, input and readback.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-f7ab0a2a5deb2f5b59d2f8dd"></a>
- `org.apache.logging.log4j.core.appender.rolling.PatternProcessor#<init>(Ljava/lang/String;)V` (changed). old unknown in slot 1 `0ff2c4356701`, new unknown in slot 1 `538564676d2e`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-704cb26f2d31edfbd6e412b8"></a>
- `org.apache.logging.log4j.core.appender.rolling.PatternProcessor#getNextTime(JIZ)J` (changed). old unknown in slot 1 `0ff2c4356701`, new unknown in slot 1 `538564676d2e`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-0d8a0f1df3d33432661e0471"></a>
- `org.apache.logging.log4j.core.pattern.DatePatternConverter#getTimeZone()Ljava/util/TimeZone;` (added). new unknown in slot 1 `3eaffab3d596`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-aa2f3cd72ef79e2c5844fd9e"></a>
- `org.apache.logging.log4j.core.pattern.DatePatternConverter$FixedFormatter#getTimeZone()Ljava/util/TimeZone;` (added). new unknown in slot 1 `ab47621be416`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-27cd71da9a6037250e2767dc"></a>
- `org.apache.logging.log4j.core.pattern.DatePatternConverter$Formatter#getTimeZone()Ljava/util/TimeZone;` (added). new unknown in slot 1 `549980e869f6`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-4e2e40590eb717876371dd2a"></a>
- `org.apache.logging.log4j.core.pattern.DatePatternConverter$PatternFormatter#getTimeZone()Ljava/util/TimeZone;` (added). new unknown in slot 1 `97fea6c0baa7`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `org/apache/logging/log4j/core/appender/rolling/PatternProcessor`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$CachedTime`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$FixedFormatter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$Formatter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$PatternFormatter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$UnixFormatter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$UnixMillisFormatter`

<a id="uncertainClasses"></a>
**Class-level uncertainties**

- `org/apache/logging/log4j/core/pattern/DatePatternConverter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$CachedTime`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$UnixFormatter`
- `org/apache/logging/log4j/core/pattern/DatePatternConverter$UnixMillisFormatter`

<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero changed resources, provider moves, other physical changes.

### Inventory limits

- the saved record lacks the full ordered deployment identities
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
