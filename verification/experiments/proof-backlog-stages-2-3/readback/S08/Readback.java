class Readback {
    static String inspect(String name,long[] v) {
        int n=(int)v[0];
        return String.format("selector=%d double=%016x/%016x float=%08x/%08x",n,
                Study.doubles(n,true),Study.doubles(n,false),Study.floats(n,true),Study.floats(n,false));
    }
}
