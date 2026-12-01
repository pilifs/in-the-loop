import java.util.*;
import org.apache.lucene.index.Term;
import org.apache.lucene.search.WildcardQuery;
import org.apache.lucene.util.automaton.*;

public class PublicCaller {
    static Automaton build(String pattern) {
        return WildcardQuery.toAutomaton(new Term("f",pattern));
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String pattern = q == 2 ? "**a" : q == 3 ? "a\\*\\*" : "a**";
        Automaton raw = build(pattern);
        String[] words = q == 3 ? new String[]{"","a","ab","ba","b","a**"} : new String[]{"","a","ab","ba","b"};
        Automaton det = Operations.determinize(raw,Operations.DEFAULT_DETERMINIZE_WORK_LIMIT);
        CharacterRunAutomaton runner = new CharacterRunAutomaton(det);
        List<Boolean> members = new ArrayList<>();
        for (String word : words) members.add(runner.run(word));
        if (q == 3) return members.toString();
        if (q == 4) {
            List<Boolean> other = new ArrayList<>();
            for (String word : words) other.add(Operations.run(det,word));
            return members + "|" + other;
        }
        Automaton ref = build(q == 2 ? "*a" : "a*");
        CharacterRunAutomaton one = new CharacterRunAutomaton(Operations.determinize(ref,Operations.DEFAULT_DETERMINIZE_WORK_LIMIT));
        List<Boolean> reference = new ArrayList<>();
        for (String word : words) reference.add(one.run(word));
        return members + "|" + reference + "|" + raw.getNumStates() + "," + raw.getNumTransitions()
                + "|" + ref.getNumStates() + "," + ref.getNumTransitions();
    }
}
