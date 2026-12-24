import org.springframework.batch.core.ExitStatus;

public class LostException {
    public static void main(String[] args) {
        ExitStatus failed = new ExitStatus("FAILED", "writing", new IllegalStateException("disk full"));

        System.out.println("original:            " + failed.getExitException());
        System.out.println("replaceExitCode:     " + failed.replaceExitCode("STOPPED").getExitException());
        System.out.println("addExitDescription:  " + failed.addExitDescription("step 3").getExitException());
    }
}
