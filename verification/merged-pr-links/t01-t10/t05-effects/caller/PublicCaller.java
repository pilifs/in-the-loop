import org.springframework.boot.jarmode.tools.ToolsJarMode;

public class PublicCaller {
    public static String observe(String[] args) {
        new ToolsJarMode().run("tools", args);
        return "completed";
    }
}
