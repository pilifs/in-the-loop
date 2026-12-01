import java.io.*;
import java.util.*;
import org.apache.lucene.analysis.*;
import org.apache.lucene.analysis.pattern.*;
import org.apache.lucene.analysis.tokenattributes.*;
import org.apache.lucene.util.automaton.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        SimplePatternTokenizer.class.getConstructor(String.class);
        try {
            Tokenizer tokenizer;
            if(q==3)tokenizer=new SimplePatternTokenizer(Operations.determinize(new RegExp("ab|ac").toAutomaton(),Operations.DEFAULT_DETERMINIZE_WORK_LIMIT));
            else if(q==4)tokenizer=new SimplePatternSplitTokenizer("ab|ac");
            else tokenizer=new SimplePatternTokenizer("ab|ac");
            try(tokenizer){
                tokenizer.setReader(new StringReader(q==2?"xac!ab?":"xab!ac?"));
                var term=tokenizer.addAttribute(CharTermAttribute.class);var offset=tokenizer.addAttribute(OffsetAttribute.class);
                List<String> tokens=new ArrayList<>();tokenizer.reset();
                while(tokenizer.incrementToken())tokens.add(term.toString()+":"+offset.startOffset()+":"+offset.endOffset());
                tokenizer.end();return tokens.toString();
            }
        } catch(IllegalArgumentException e){return e.getClass().getSimpleName();}
    }
}
