import java.util.*;
import org.apache.lucene.index.*;
import org.apache.lucene.document.*;
import org.apache.lucene.store.*;
import org.apache.lucene.search.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==4) {
            try(Directory dir=new ByteBuffersDirectory(); IndexWriter w=new IndexWriter(dir,new IndexWriterConfig())) {
                for(int n=0;n<3;n++) {
                    Document d=new Document();
                    if(n!=1)d.add(SortedNumericDocValuesField.indexedField("f",100+n));
                    w.addDocument(d);
                }
                w.commit();
                try(DirectoryReader r=DirectoryReader.open(w)) {
                    IndexSearcher search=new IndexSearcher(r);
                    Query range=SortedNumericDocValuesField.newSlowRangeQuery("f",0,250);
                    Query rewritten=search.rewrite(range);
                    List<Integer> hits=new ArrayList<>();
                    for(ScoreDoc hit:search.search(range,10,Sort.INDEXORDER).scoreDocs)hits.add(hit.doc);
                    return (rewritten instanceof FieldExistsQuery e ? "exists:"+e.getField() : rewritten.getClass().getSimpleName())+"|"+hits;
                }
            }
        }
        try(MultiReader empty=new MultiReader()) {
            IndexSearcher search=new IndexSearcher(empty);
            Query a=q==3?new MatchAllDocsQuery():new TermQuery(new Term("f","x"));
            Query b=q==3?a:new TermQuery(new Term("f","x"));
            Query wrapper=new IndexOrDocValuesQuery(q==2?b:a,q==2?a:b);
            Query chosen=wrapper.rewrite(search);
            if(q==3)return chosen.getClass().getSimpleName();
            return (chosen==a?"A":chosen==b?"B":chosen==wrapper?"wrapper":"other")+"|"+a.equals(b);
        }
    }
}
