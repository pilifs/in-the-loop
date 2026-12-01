import java.util.*;
import org.apache.lucene.index.*;
import org.apache.lucene.document.*;
import org.apache.lucene.store.*;
import org.apache.lucene.search.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        IndexWriterConfig config=new IndexWriterConfig().setMergePolicy(NoMergePolicy.INSTANCE);
        try(Directory dir=new ByteBuffersDirectory(); IndexWriter writer=new IndexWriter(dir,config)) {
            for(int i=0;i<6;i++) {
                if(q==5 && i==5)writer.commit();
                Document doc=new Document();
                doc.add(new IntPoint("tag",i==5?1:i));
                if(i<5)doc.add(new KnnFloatVectorField("f",new float[]{i,i},VectorSimilarityFunction.EUCLIDEAN));
                writer.addDocument(doc);
            }
            writer.commit();
            try(DirectoryReader reader=DirectoryReader.open(writer)) {
                IndexSearcher search=new IndexSearcher(reader);
                Query query=new KnnFloatVectorQuery("f",new float[]{2,3},3,IntPoint.newRangeQuery("tag",0,2));
                if(q==4) {
                    List<Integer> ids=new ArrayList<>(); float previous=Float.POSITIVE_INFINITY; boolean desc=true,matches=true;
                    for(ScoreDoc hit:search.search(query,10).scoreDocs) {
                        ids.add(hit.doc); desc &= hit.score<previous; previous=hit.score; matches &= search.explain(query,hit.doc).isMatch();
                    }
                    return ids+"|"+desc+"|"+matches;
                }
                int[] docs=q==1?new int[]{3,5}:q==2?new int[]{5,3}:q==3?new int[]{2}:new int[]{5};
                List<String> explanations=new ArrayList<>();
                for(int doc:docs) {
                    Explanation e=search.explain(query,doc);
                    explanations.add(e.isMatch()+":"+Float.compare(e.getValue().floatValue(),0f)+":"+e.getDescription());
                }
                return explanations.toString();
            }
        }
    }
}
