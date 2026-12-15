public class Grid {
    public static void main(String[] args) {
        for (int i=0; i<84; i++)
            System.out.printf("%d %016x %016x %08x %08x%n",i,Study.doubles(i,true),Study.doubles(i,false),
                              Study.floats(i,true),Study.floats(i,false));
    }
}
