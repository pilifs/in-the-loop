import java.util.*;
import tools.jackson.core.*;
import tools.jackson.core.json.JsonFactory;
import tools.jackson.core.util.JsonParserSequence;

public class PublicCaller {
    static void drain(JsonParser parser,List<Integer> values){
        while(parser.nextToken()!=null)values.add(parser.getIntValue());
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<Integer> values=new ArrayList<>();
        ObjectReadContext ctx=new ObjectReadContext.Base(){
            public <T extends TreeNode> T readTree(JsonParser p){drain(p,values);return null;}
            public <T> T readValue(JsonParser p,Class<T> type){drain(p,values);return null;}
        };
        var factory=new JsonFactory();
        try(JsonParser a=factory.createParser(ctx,"1 2");JsonParser b=factory.createParser(ctx,"3");
            JsonParser sequence=JsonParserSequence.createFlattened(false,q==2?b:a,q==2?a:b)){
            if(q==3)drain(sequence,values);
            else if(q==4)sequence.readValueAs(Object.class);
            else if(q==5){
                while(sequence.nextValue()!=null) values.add(sequence.getIntValue());
                return values+"|"+(sequence.nextToken()==null?"EOF":sequence.getIntValue());
            } else sequence.readValueAsTree();
            return values.toString();
        }
    }
}
