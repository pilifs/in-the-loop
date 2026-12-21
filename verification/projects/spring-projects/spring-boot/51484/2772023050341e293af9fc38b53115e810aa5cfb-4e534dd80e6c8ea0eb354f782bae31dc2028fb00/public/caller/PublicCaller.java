import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;

import org.springframework.context.ApplicationContext;
import org.springframework.context.support.AbstractResourceBasedMessageSource;
import org.springframework.context.support.ReloadableResourceBundleMessageSource;
import org.springframework.core.io.DefaultResourceLoader;

public class PublicCaller {
    /** Looked up by name, so that this caller loads on a revision that has no such type. */
    static final String CONFIGURER = "org.springframework.boot.autoconfigure.context.ResourceBasedMessageSourceConfigurer";

    /** Two bundles that both define greeting, in a resource root and a class loader of their own. */
    static String files(Path root) throws Exception {
        return "files: " + Recorder.put(root, "proof/a.properties", "greeting=Alpha\n", StandardCharsets.ISO_8859_1) + "; "
                + Recorder.put(root, "proof/b.properties", "greeting=Bravo\n", StandardCharsets.ISO_8859_1);
    }

    /** Type absence, a missing bean and a failed call are three different answers. */
    static String configurer(ApplicationContext context, ClassLoader loader, AbstractResourceBasedMessageSource target,
            boolean configure) {
        Class<?> type;
        try {
            type = Class.forName(CONFIGURER, false, loader);
        } catch (ClassNotFoundException ex) {
            return "configurer: type=absent";
        }
        Map<String, ?> beans = context.getBeansOfType(type);
        String found = "configurer: type=present beans=" + beans.size();
        if (beans.size() != 1 || !configure) {
            return found + " configure=not-called";
        }
        try {
            type.getMethod("configure", AbstractResourceBasedMessageSource.class).invoke(beans.values().iterator().next(), target);
            return found + " configure=applied";
        } catch (ReflectiveOperationException ex) {
            Throwable cause = (ex.getCause() != null) ? ex.getCause() : ex;
            return found + " configure=failed " + cause.getClass().getName();
        }
    }

    /** A context that holds the application's own source, with no basenames. The codes are read in order. */
    static String custom(String order, boolean configure, String... codes) throws Exception {
        Locale.setDefault(Locale.GERMANY);
        Path root = Recorder.root("resources");
        StringBuilder out = new StringBuilder("defaultLocale=" + Locale.getDefault() + " / " + files(root));
        try (URLClassLoader loader = Recorder.loader(root, PublicCaller.class.getClassLoader())) {
            ReloadableResourceBundleMessageSource supplied = new ReloadableResourceBundleMessageSource();
            MessageContexts.runner(loader, "spring.messages.basename=" + order, "spring.messages.use-code-as-default-message=true")
                    .withBean("messageSource", ReloadableResourceBundleMessageSource.class, () -> supplied)
                    .run((context) -> {
                        out.append(" / basename=").append(order).append(" / ").append(MessageContexts.installed(context));
                        out.append(" supplied=").append(context.getBean("messageSource") == supplied);
                        DefaultResourceLoader resources = new DefaultResourceLoader(loader);
                        supplied.setResourceLoader(resources);
                        out.append(" / resolves: a=").append(resources.getResource("proof/a.properties").exists());
                        out.append(" b=").append(resources.getResource("proof/b.properties").exists());
                        out.append(" / ").append(configurer(context, loader, supplied, configure));
                        for (String code : codes) {
                            out.append(" / ").append(MessageContexts.lookup(context, code, null, Locale.ROOT));
                        }
                    });
        }
        return out.toString();
    }

    /** A context with no source of the application's. Boot decides whether to install its own. */
    static String standard(String order, boolean reportConfigurer, String... codes) throws Exception {
        Locale.setDefault(Locale.GERMANY);
        Path root = Recorder.root("resources");
        StringBuilder out = new StringBuilder("defaultLocale=" + Locale.getDefault() + " / " + files(root));
        try (URLClassLoader loader = Recorder.loader(root, PublicCaller.class.getClassLoader())) {
            MessageContexts.runner(loader, "spring.messages.basename=" + order, "spring.messages.use-code-as-default-message=true")
                    .run((context) -> {
                        out.append(" / basename=").append(order).append(" / ").append(MessageContexts.installed(context));
                        if (reportConfigurer) {
                            out.append(" / ").append(configurer(context, loader, null, false));
                        }
                        for (String code : codes) {
                            out.append(" / ").append(MessageContexts.lookup(context, code, null, Locale.ROOT));
                        }
                    });
        }
        return out.toString();
    }

    public static String observe(String[] args) throws Exception {
        String[] codes = java.util.Arrays.copyOfRange(args, 2, args.length);
        return switch (args[0]) {
            case "custom-configured" -> custom(args[1], true, codes);
            case "custom-left-alone" -> custom(args[1], false, codes);
            case "standard" -> standard(args[1], false, codes);
            case "standard-configurer" -> standard(args[1], true, codes);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
