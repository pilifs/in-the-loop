package arrayops;

public final class ReadCells {
    public static void main(String[] args) {
        for (String argument : args) {
            int code = Integer.parseInt(argument);
            System.out.println("{\"input\":" + code + ",\"result\":" + Cells.observe(code) + "}");
        }
    }
}
