import java.util.*;
import org.apache.lucene.codecs.hnsw.*;
import org.apache.lucene.index.*;
import org.apache.lucene.util.hnsw.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        FloatVectorValues values=FloatVectorValues.fromFloats(List.of(new float[]{0},new float[]{1}),1);
        List<String> calls=new ArrayList<>();
        UpdateableRandomVectorScorer updating=new UpdateableRandomVectorScorer.AbstractUpdateableRandomVectorScorer(values) {
            public void setScoringOrdinal(int n) { calls.add("set"+n); }
            public float score(int node) {calls.add("score"+node);return node+1;}
            public float bulkScore(int[] nodes,float[] scores,int count) {
                calls.add("bulk"+Arrays.toString(Arrays.copyOf(nodes,count)));
                float maximum=Float.NEGATIVE_INFINITY;
                for(int i=0;i<count;i++){scores[i]=nodes[i]+1;maximum=Math.max(scores[i],maximum);}
                return maximum;
            }
        };
        RandomVectorScorer plain=new RandomVectorScorer() {
            public float score(int n){return n+1;} public int maxOrd(){return 2;}
        };
        FlatVectorsScorer wrapped=new PrefetchableFlatVectorScorer(new FlatVectorsScorer(){
            public RandomVectorScorerSupplier getRandomVectorScorerSupplier(VectorSimilarityFunction f,KnnVectorValues v) {
                return new RandomVectorScorerSupplier() {
                    public UpdateableRandomVectorScorer scorer(){return updating;}
                    public RandomVectorScorerSupplier copy(){return this;}
                };
            }
            public RandomVectorScorer getRandomVectorScorer(VectorSimilarityFunction f,KnnVectorValues v,float[] t){return plain;}
            public RandomVectorScorer getRandomVectorScorer(VectorSimilarityFunction f,KnnVectorValues v,byte[] t){return plain;}
            public RandomVectorScorer getRandomVectorScorer(VectorSimilarityFunction f,KnnVectorValues v,short[] t){return plain;}
        });
        if(q==5) {
            try{return Float.toString(wrapped.getRandomVectorScorer(VectorSimilarityFunction.DOT_PRODUCT,values,new float[]{1}).score(1));}
            catch(ClassCastException e){return e.getClass().getSimpleName();}
        }
        var scorer=wrapped.getRandomVectorScorerSupplier(VectorSimilarityFunction.DOT_PRODUCT,values).scorer();
        scorer.setScoringOrdinal(0);calls.clear();
        if(q==3) return scorer.score(1)+"|"+calls;
        int[] nodes=q==2?new int[]{1,0}:new int[]{0,1}; float[] scores={-1,-1,77};
        float maximum=scorer.bulkScore(nodes,scores,q==4?1:2);
        return Arrays.toString(scores)+"|"+maximum+"|"+calls;
    }
}
