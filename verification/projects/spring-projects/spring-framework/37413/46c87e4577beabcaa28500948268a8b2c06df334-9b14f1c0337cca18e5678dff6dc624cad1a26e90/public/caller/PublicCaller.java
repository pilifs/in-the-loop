import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import org.springframework.core.annotation.AliasFor;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.core.annotation.AnnotationConfigurationException;

public class PublicCaller {
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Base { String foo() default ""; }

    @Base @Retention(RetentionPolicy.RUNTIME)
    public @interface BlankValue {
        @AliasFor(annotation = Base.class, value = " ", attribute = "foo")
        String bar() default "v";
    }

    @Base @Retention(RetentionPolicy.RUNTIME)
    public @interface EmptyValue {
        @AliasFor(annotation = Base.class, value = "", attribute = "foo")
        String bar() default "v";
    }

    @Base @Retention(RetentionPolicy.RUNTIME)
    public @interface RepeatedName {
        @AliasFor(annotation = Base.class, value = "foo", attribute = "foo")
        String bar() default "v";
    }

    @Base @Retention(RetentionPolicy.RUNTIME)
    public @interface BlankAttribute {
        @AliasFor(annotation = Base.class, value = "foo", attribute = " ")
        String bar() default "v";
    }

    @BlankValue public static class First {}
    @EmptyValue public static class Empty {}
    @RepeatedName public static class Both {}
    @BlankAttribute public static class Swapped {}

    public static String observe(String[] args) {
        Class<?> host = switch (args[0]) {
            case "1" -> First.class;
            case "2" -> Empty.class;
            case "3" -> Both.class;
            case "4" -> Swapped.class;
            default -> throw new IllegalArgumentException(args[0]);
        };
        try {
            Base base = AnnotatedElementUtils.getMergedAnnotation(host, Base.class);
            return base == null ? "missing" : "foo=" + base.foo();
        } catch (AnnotationConfigurationException error) {
            Throwable cause = error.getCause();
            return "throws=" + error.getClass().getName()
                    + " cause=" + (cause == null ? "none" : cause.getClass().getName())
                    + " diagnostic=" + error.getMessage();
        }
    }
}
