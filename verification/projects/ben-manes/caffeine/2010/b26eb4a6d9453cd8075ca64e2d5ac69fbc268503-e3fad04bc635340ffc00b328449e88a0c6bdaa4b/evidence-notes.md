# Observable JMX interactions

On each already-disabled operation the parent queried the real platform MBeanServer once and landed made zero queries. Neither called unregisterMBean on an empty result. Enabling then disabling management on a fresh named cache caused one query and one actual unregister on both systems. Independent before/after reads found the bean present and then absent. The forwarding server probe delegates to the platform server.

This first comparison uses the exact JCache JARs with the prepared Caffeine core 3.2.4. The original-core reassessment retains the sibling core built from the two source pins. [First observations](runs/20261203-121500-verification-intake-caffeine-2010-8bf88887/observations.json) · [First observation runtime](public/runtime.json)
