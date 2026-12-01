/** The change-plan tracer watches this single call into the frozen, project-specific caller. */
public class UpgradeProbe {
    public static String observe(String[] args) throws Exception {
        return PublicCaller.observe(args);
    }
}
