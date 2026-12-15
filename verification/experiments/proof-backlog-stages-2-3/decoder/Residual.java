package chunks;

import java.nio.charset.StandardCharsets;

public final class Residual {
    static final String TRIPLE = "\ud83d\ude00\ud83d\ude00\ud83d\ude00";
    static int slices;
    static int masks;
    static int eof;
    static boolean accept(String expected, Inputs.Result read) { return expected.equals(read.text()) && read.eof(); }
    // Right text through the first EOF, deliberately one further character on the next read.
    static Inputs.Result extra() throws Exception {
        try (java.io.Reader in = new java.io.Reader() {
            int position;
            public int read(char[] dst, int off, int len) {
                if (len == 0) return 0;
                switch (position++) {
                    case 0: dst[off]='A'; return 1;
                    case 2: dst[off]='B'; return 1;
                    default: return -1;
                }
            }
            public void close() {}
        }) {
            StringBuilder text = new StringBuilder();
            int c;
            while ((c=in.read())!=-1) text.append((char)c);
            return new Inputs.Result(text.toString(),in.read()==-1);
        }
    }
    public static void main(String[] args) throws Exception {
        byte[] bytes = TRIPLE.getBytes(StandardCharsets.UTF_8);
        String[][] table = new String[12][13];
        for (int a=0; a<12; a++) {
            for (int b=a+1; b<=12; b++) {
                byte[] buffer = new byte[16];
                System.arraycopy(bytes,a,buffer,0,b-a);
                String s = new StringBuilder().append(new String(buffer,0,b-a,StandardCharsets.UTF_8)).toString();
                table[a][b] = s;
                System.out.print("slice " + a + " " + b + " ");
                for (int i=0; i<s.length(); i++) System.out.printf("%04x",(int)s.charAt(i));
                System.out.println();
                slices++;
            }
        }
        for (int cuts=0; cuts<2048; cuts++) {
            int code=3530+cuts;
            Inputs.Input in=Inputs.at(code);
            if (!in.word().equals(TRIPLE) || in.cuts()!=cuts || !java.util.Arrays.equals(in.bytes(),bytes)) throw new AssertionError(code);
            int start=0;
            StringBuilder composed = new StringBuilder();
            for (int end=1; end<=12; end++) {
                if (end==12 || (cuts & (1<<(end-1)))!=0) {
                    composed.append(table[start][end]);
                    start=end;
                }
            }
            Inputs.Result real=Decoder.decode(in.bytes(),in.cuts());
            if (!accept(composed.toString(),real) || Inputs.eof(code)!=1) throw new AssertionError(code);
            masks++;
        }
        int mismatches=0;
        for (int i=0;i<5578;i++) {
            if (Inputs.eof(i)!=1) throw new AssertionError(i);
            if (Inputs.units(i)!=1) mismatches++;
            eof++;
        }
        if (mismatches!=5448 || Inputs.units(2)!=1 || Inputs.units(3)!=0 || !extra().text().equals("A") || accept("A",extra()))
            throw new AssertionError("text/EOF discriminator");
        System.out.println("slices="+slices+" masks="+masks+" eof="+eof+" badText="+mismatches+" rejectedExtra=true");
    }
}
