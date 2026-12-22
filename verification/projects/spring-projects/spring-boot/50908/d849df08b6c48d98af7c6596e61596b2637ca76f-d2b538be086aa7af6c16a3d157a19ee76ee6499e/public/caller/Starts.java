/**
 * How a context start ended. No row of the brief predicts a failed start: if one happens, the row returns this text in
 * place of its reading, so that the failure is recorded and not mistaken for a setting.
 */
public final class Starts {
    private Starts() {
    }

    /** The class and message of the failure and of each cause, at most twelve deep. */
    static String failure(Throwable failure) {
        StringBuilder out = new StringBuilder("the context failed to start: ");
        int depth = 0;
        for (Throwable cause = failure; cause != null && depth < 12; cause = cause.getCause(), depth++) {
            String message = String.valueOf(cause.getMessage());
            out.append((depth == 0) ? "" : " <- ").append(cause.getClass().getName()).append(": ")
                .append(Recorder.text((message.length() > 300) ? message.substring(0, 300) : message));
        }
        return out.toString();
    }
}
