import java.lang.reflect.Proxy;
import java.util.Locale;
import java.util.Map;

import jakarta.validation.MessageInterpolator;
import jakarta.validation.Validation;
import jakarta.validation.ValidationException;
import jakarta.validation.metadata.ConstraintDescriptor;

import org.springframework.boot.validation.MessageInterpolatorFactory;
import org.springframework.context.support.StaticMessageSource;

public class PublicCaller {
    /** A fixed interpolation context: no validated value, a descriptor with no attributes, nothing to unwrap. */
    static MessageInterpolator.Context context() {
        ConstraintDescriptor<?> descriptor = (ConstraintDescriptor<?>) Proxy.newProxyInstance(PublicCaller.class.getClassLoader(),
                new Class<?>[] { ConstraintDescriptor.class }, (proxy, method, arguments) -> switch (method.getName()) {
                    case "getAttributes" -> Map.of();
                    case "toString" -> "descriptor without attributes";
                    case "hashCode" -> 0;
                    case "equals" -> proxy == arguments[0];
                    default -> null;
                });
        return new MessageInterpolator.Context() {
            @Override
            public ConstraintDescriptor<?> getConstraintDescriptor() {
                return descriptor;
            }

            @Override
            public Object getValidatedValue() {
                return null;
            }

            @Override
            public <T> T unwrap(Class<T> type) {
                throw new ValidationException("nothing to unwrap");
            }
        };
    }

    static String interpolate(MessageInterpolator interpolator, String template, MessageInterpolator.Context context) {
        try {
            return Recorder.string(interpolator.interpolate(template, context, Locale.ENGLISH));
        } catch (RuntimeException ex) {
            return Recorder.thrown(ex);
        }
    }

    /** The factory's interpolator on the template, beside the provider's own default interpolator on the literal text. */
    static String single(String top, String template, String literal) {
        Locale.setDefault(Locale.GERMANY);
        StaticMessageSource source = new StaticMessageSource();
        source.addMessage("top", Locale.ENGLISH, top);
        source.addMessage("other", Locale.ENGLISH, "otherValue");
        MessageInterpolator interpolator = new MessageInterpolatorFactory(source).getObject();
        MessageInterpolator alone = Validation.byDefaultProvider().configure().getDefaultMessageInterpolator();
        MessageInterpolator.Context context = context();
        String result = interpolate(interpolator, template, context);
        String provider = interpolate(alone, literal, context);
        return "interpolator=" + interpolator.getClass().getName() + " provider=" + alone.getClass().getName()
                + " / messages: top=" + top + " other=otherValue / template=" + Recorder.string(template) + " / result=" + result
                + " / providerAlone(" + Recorder.string(literal) + ")=" + provider + " / resultEqualsProviderAlone="
                + result.equals(provider) + " / afterwards, the same interpolator on {top}: " + interpolate(interpolator, "{top}", context);
    }

    /**
     * Every template of one to five characters over an opening brace, a closing brace, a backslash and the two registered
     * codes t and o. For a template with no opening brace the provider alone is asked as well.
     */
    static String everyTemplate() {
        Locale.setDefault(Locale.GERMANY);
        StaticMessageSource source = new StaticMessageSource();
        source.addMessage("t", Locale.ENGLISH, "o");
        source.addMessage("o", Locale.ENGLISH, "v");
        MessageInterpolator interpolator = new MessageInterpolatorFactory(source).getObject();
        MessageInterpolator alone = Validation.byDefaultProvider().configure().getDefaultMessageInterpolator();
        MessageInterpolator.Context context = context();
        char[] alphabet = { '{', '}', (char) 92, 't', 'o' };
        int templates = 0;
        int outOfBounds = 0;
        int otherThrown = 0;
        int returned = 0;
        int noOpening = 0;
        int noOpeningThrew = 0;
        int noOpeningAsProvider = 0;
        String firstOutOfBounds = "none";
        for (int length = 1; length <= 5; length++) {
            int count = (int) Math.pow(alphabet.length, length);
            char[] units = new char[length];
            for (int n = 0; n < count; n++) {
                int rest = n;
                for (int i = length - 1; i >= 0; i--) {
                    units[i] = alphabet[rest % alphabet.length];
                    rest /= alphabet.length;
                }
                String template = new String(units);
                templates++;
                String result = null;
                try {
                    result = interpolator.interpolate(template, context, Locale.ENGLISH);
                    returned++;
                } catch (StringIndexOutOfBoundsException ex) {
                    outOfBounds++;
                    if (firstOutOfBounds.equals("none")) {
                        firstOutOfBounds = Recorder.string(template);
                    }
                } catch (RuntimeException ex) {
                    otherThrown++;
                }
                if (template.indexOf('{') < 0) {
                    noOpening++;
                    if (result == null) {
                        noOpeningThrew++;
                    } else if (result.equals(alone.interpolate(template, context, Locale.ENGLISH))) {
                        noOpeningAsProvider++;
                    }
                }
            }
        }
        return "interpolator=" + interpolator.getClass().getName() + " provider=" + alone.getClass().getName()
                + " / messages: t=o o=v / templates=" + templates + " returned=" + returned + " outOfBounds=" + outOfBounds
                + " otherThrown=" + otherThrown + " / withoutOpeningBrace=" + noOpening + " threw=" + noOpeningThrew
                + " equalsProviderAlone=" + noOpeningAsProvider + " / firstOutOfBounds=" + firstOutOfBounds;
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "single" -> single(args[1], args[2], args[3]);
            case "every-template" -> everyTemplate();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
