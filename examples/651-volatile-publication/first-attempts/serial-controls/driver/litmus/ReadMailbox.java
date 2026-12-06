package litmus;

public final class ReadMailbox {
    public static void main(String[] args) {
        for (String argument : args) {
            int selector = Integer.parseInt(argument);
            System.out.println("{\"selector\":" + selector + ",\"result\":" + Mailbox.serial(selector) + "}");
        }
    }
}
