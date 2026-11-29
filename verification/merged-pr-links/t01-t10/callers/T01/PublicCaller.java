package campaign;

import ch.qos.logback.classic.LoggerContext;
import ch.qos.logback.classic.PatternLayout;
import ch.qos.logback.classic.spi.LoggingEvent;
import org.apache.logging.log4j.Level;
import org.apache.logging.log4j.core.impl.Log4jLogEvent;
import org.springframework.boot.ansi.AnsiElement;
import org.springframework.boot.ansi.AnsiOutput;
import org.springframework.boot.logging.logback.ColorConverter;

public class PublicCaller {
    public static class Marker extends ColorConverter {
        @Override protected String toAnsiString(String text, AnsiElement element) { return "marker"; }
    }

    static String log4j(String options) {
        var converter = org.springframework.boot.logging.log4j2.ColorConverter.newInstance(null, new String[]{"in", options});
        var text = new StringBuilder();
        converter.format(Log4jLogEvent.newBuilder().setLevel(Level.INFO).build(), text);
        return text.toString();
    }

    static String logback(String options, boolean override) {
        var ctx = new LoggerContext();
        var layout = new PatternLayout();
        try {
            layout.setContext(ctx);
            layout.getInstanceConverterMap().put("clr", override ? Marker::new : ColorConverter::new);
            layout.setPattern("%clr(%msg){" + options + "}");
            layout.start();
            var event = new LoggingEvent();
            event.setLevel(ch.qos.logback.classic.Level.INFO);
            event.setMessage("in");
            return layout.doLayout(event);
        }
        finally { layout.stop(); ctx.stop(); }
    }

    public static void observe(int id) throws Exception {
        var previous = AnsiOutput.getEnabled();
        try {
            AnsiOutput.setEnabled(AnsiOutput.Enabled.ALWAYS);
            String options = switch (id) { case 2 -> "blue,red"; case 3, 5 -> "red"; default -> "red,blue"; };
            String output = id <= 3 ? log4j(options) : logback(options, id == 5);
            Evidence.field("output", output);
            if (id >= 4) Evidence.bind(ColorConverter.class);
            if (id == 4) Evidence.field("sameAsLog4j", output.equals(log4j(options)));
        }
        finally { AnsiOutput.setEnabled(previous); }
    }
}
