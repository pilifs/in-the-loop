import java.util.StringJoiner;
import java.util.function.Supplier;

import org.springframework.boot.context.properties.source.ConfigurationPropertyName;
import org.springframework.boot.context.properties.source.InvalidConfigurationPropertyNameException;

public class PublicCaller {
    private static String elements(ConfigurationPropertyName name) {
        if (name == null) return "null";
        var parts = new StringJoiner(", ", "[", "]");
        for (int i = 0; i < name.getNumberOfElements(); i++) {
            String text = name.getElement(i, ConfigurationPropertyName.Form.ORIGINAL);
            parts.add(name.isNumericIndex(i) ? "index(" + text + ")" : text);
        }
        return name.getNumberOfElements() + " " + parts;
    }

    private static String read(Supplier<ConfigurationPropertyName> operation) {
        try {
            return elements(operation.get());
        }
        catch (InvalidConfigurationPropertyNameException ex) {
            var chars = new StringJoiner(",");
            ex.getInvalidCharacters().forEach(c -> chars.add("U+%04X".formatted((int) c)));
            return ex.getClass().getName() + " name=" + ex.getName()
                    + " invalid=" + chars + " cause=" + ex.getCause();
        }
    }

    public static String observe(String[] args) {
        var app = ConfigurationPropertyName.of("app");
        String input = args[0];
        if (args.length == 2 && args[1].equals("append")) {
            String result = read(() -> app.append(input));
            return "append=" + result + " / receiver=" + app + " " + elements(app);
        }
        boolean valid = ConfigurationPropertyName.isValid(input);
        String optional = read(() -> ConfigurationPropertyName.ofIfValid(input));
        String strict = read(() -> ConfigurationPropertyName.of(input));
        return "valid=" + valid + " / ofIfValid=" + optional + " / of=" + strict;
    }
}
