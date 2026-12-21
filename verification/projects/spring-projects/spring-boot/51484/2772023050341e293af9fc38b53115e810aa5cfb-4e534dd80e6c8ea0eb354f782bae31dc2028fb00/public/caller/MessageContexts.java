import java.util.Locale;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.context.MessageSourceAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.support.ResourceBundleMessageSource;

/** The auto-configuration harness shared by the U11 and U12 callers (EW-1 of the brief). */
final class MessageContexts {
    private MessageContexts() {
    }

    /** A runner over the message auto-configuration alone, with a class loader and properties of its own. */
    static ApplicationContextRunner runner(ClassLoader loader, String... properties) {
        return new ApplicationContextRunner().withClassLoader(loader)
                .withConfiguration(AutoConfigurations.of(MessageSourceAutoConfiguration.class))
                .withPropertyValues(properties);
    }

    /** The bean named messageSource: its class, and whether it is the bundle source Boot activates. */
    static String installed(ApplicationContext context) {
        Object bean = context.getBean("messageSource");
        return "messageSource=" + bean.getClass().getName() + " bundleSource=" + (bean instanceof ResourceBundleMessageSource);
    }

    /** One lookup through the context. With no fallback the context throws for a code that nothing resolves. */
    static String lookup(ApplicationContext context, String code, String fallback, Locale locale) {
        try {
            String message = (fallback == null) ? context.getMessage(code, null, locale)
                    : context.getMessage(code, null, fallback, locale);
            return code + "=" + Recorder.string(message);
        } catch (RuntimeException ex) {
            return code + "=" + Recorder.thrown(ex);
        }
    }
}
