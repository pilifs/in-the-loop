/** Runs one history of an earlier review's caller and prints what it observed (observe.sh). */
public final class Observe {
    public static void main(String[] args) throws Exception {
        String observed = PublicCaller.observe(new String[] {args[2]});
        System.out.println("observed " + args[0] + " " + args[1] + " " + args[2] + ": " + observed);
    }
}
