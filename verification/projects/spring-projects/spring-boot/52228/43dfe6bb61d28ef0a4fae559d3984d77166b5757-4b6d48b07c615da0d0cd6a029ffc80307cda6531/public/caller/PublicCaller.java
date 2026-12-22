import java.util.List;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.LoggerContext;
import ch.qos.logback.classic.PatternLayout;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.classic.spi.LoggingEvent;
import ch.qos.logback.core.pattern.LiteralConverter;

import org.springframework.boot.ansi.AnsiOutput;
import org.springframework.boot.logging.logback.ColorConverter;

public class PublicCaller {
    static LoggingEvent event(Level level) {
        LoggingEvent event = new LoggingEvent();
        event.setLevel(level);
        event.setMessage("in");
        return event;
    }

    /** A new converter around the literal child "in", started on these options. */
    static ColorConverter started(List<String> options) {
        ColorConverter converter = new ColorConverter();
        converter.setChildConverter(new LiteralConverter<ILoggingEvent>("in"));
        converter.setOptionList(options);
        converter.start();
        return converter;
    }

    /** The complete text of one conversion, the escape character and every other control as its code unit. */
    static String convert(ColorConverter converter, Level level) {
        return Recorder.text(converter.convert(event(level)));
    }

    /** One conversion on "bold, red", then stop, new options and a second start of the same converter. */
    static String restarted(List<String> second) {
        ColorConverter converter = started(List.of("bold, red"));
        String first = convert(converter, Level.WARN);
        converter.stop();
        converter.setOptionList(second);
        converter.start();
        return "[" + first + ", " + convert(converter, Level.WARN) + "]";
    }

    /**
     * The same two events through a PatternLayout, as a log consumer reaches the converter, with a stop, a new
     * pattern and a second start of the layout between them. The reader follows case T01 of the t01-t10 campaign.
     */
    static String layout() {
        LoggerContext context = new LoggerContext();
        PatternLayout layout = new PatternLayout();
        try {
            layout.setContext(context);
            layout.getInstanceConverterMap().put("clr", ColorConverter::new);
            layout.setPattern("%clr(%msg){bold, red}");
            layout.start();
            String first = Recorder.text(layout.doLayout(event(Level.WARN)));
            layout.stop();
            layout.setPattern("%clr(%msg)");
            layout.start();
            return "[" + first + ", " + Recorder.text(layout.doLayout(event(Level.WARN))) + "]";
        }
        finally {
            layout.stop();
            context.stop();
        }
    }

    public static String observe(String[] args) {
        AnsiOutput.Enabled previous = AnsiOutput.getEnabled();
        try {
            AnsiOutput.setEnabled(AnsiOutput.Enabled.ALWAYS);
            switch (args[0]) {
                case "once":
                    return convert(started(List.of(args[1])), Level.WARN);
                case "empty":
                    return convert(started(List.of()), Level.WARN);
                case "successive": {
                    ColorConverter converter = started(List.of("unknown"));
                    String first = convert(converter, Level.WARN);
                    String second = convert(converter, Level.ERROR);
                    return "[" + first + ", " + second + ", " + convert(converter, Level.WARN) + "]";
                }
                case "restart-empty":
                    return restarted(List.of());
                case "restarts":
                    return "blue=" + restarted(List.of("blue")) + " unknown=" + restarted(List.of("unknown")) + " null="
                            + restarted(null);
                case "layout":
                    return layout();
                default:
                    throw new IllegalArgumentException(args[0]);
            }
        }
        finally {
            AnsiOutput.setEnabled(previous);
        }
    }
}
