import java.io.*;
import java.util.*;
import org.apache.lucene.index.*;
import org.apache.lucene.codecs.*;
import org.apache.lucene.document.*;
import org.apache.lucene.search.*;
import org.apache.lucene.store.*;
import org.apache.lucene.util.BytesRef;

public class PublicCaller {
    record Publication(String segment,String suffix,String num,String tag) {}
    static String kind(FieldInfos infos,String field) {
        FieldInfo info=infos.fieldInfo(field);return info==null?"absent":info.getDocValuesType().name();
    }
    static String read(DirectoryReader reader,String id) throws IOException {
        int doc=new IndexSearcher(reader).search(new TermQuery(new Term("id",id)),1).scoreDocs[0].doc;
        LeafReaderContext ctx=reader.leaves().get(ReaderUtil.subIndex(doc,reader.leaves()));
        int local=doc-ctx.docBase;
        BinaryDocValues b=ctx.reader().getBinaryDocValues("tag"); NumericDocValues n=ctx.reader().getNumericDocValues("num");
        return (b!=null && b.advanceExact(local)?b.binaryValue().utf8ToString():"absent")+","
                +(n!=null && n.advanceExact(local)?Long.toString(n.longValue()):"absent");
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==1)throw new IllegalArgumentException("the unavailable generation-cutoff history is not a registered executable row");
        Codec base=Codec.getDefault();
        List<Publication> writes=new ArrayList<>();
        Codec recorder=new FilterCodec(base.getName(),base) {
            public FieldInfosFormat fieldInfosFormat() {
                FieldInfosFormat original=base.fieldInfosFormat();
                return new FieldInfosFormat() {
                    public FieldInfos read(Directory d,SegmentInfo info,String suffix,IOContext ctx) throws IOException {
                        return original.read(d,info,suffix,ctx);
                    }
                    public void write(Directory d,SegmentInfo info,String suffix,FieldInfos fields,IOContext ctx) throws IOException {
                        writes.add(new Publication(info.name,suffix,kind(fields,"num"),kind(fields,"tag")));
                        original.write(d,info,suffix,fields,ctx);
                    }
                };
            }
        };
        IndexWriterConfig cfg=new IndexWriterConfig().setCodec(recorder).setMergePolicy(NoMergePolicy.INSTANCE);
        try(Directory dir=new ByteBuffersDirectory(); IndexWriter writer=new IndexWriter(dir,cfg)){
            Document a=new Document(); a.add(new StringField("id","a",Field.Store.NO));a.add(new NumericDocValuesField("num",1));
            writer.addDocument(a);writer.commit();
            String target=writes.get(0).segment();
            Document c=new Document();c.add(new StringField("id","c",Field.Store.NO));c.add(new BinaryDocValuesField("tag",new BytesRef("c")));
            writer.addDocument(c);writer.commit();
            try(DirectoryReader old=DirectoryReader.open(writer)){
                writes.clear();
                Term id=new Term("id","a");
                if(q==3||q==5)writer.updateNumericDocValue(id,"num",7);
                else writer.updateDocValues(id,new NumericDocValuesField("num",7),new BinaryDocValuesField("tag",new BytesRef("a")));
                writer.commit();
                if(q!=4) {
                    List<String> publications=new ArrayList<>();
                    for(Publication p:writes)if(p.segment().equals(target)&&!p.suffix().isEmpty())publications.add(p.num()+","+p.tag());
                    if(q==5) {
                        var method=FieldInfosFormat.class.getMethod("write",Directory.class,SegmentInfo.class,String.class,FieldInfos.class,IOContext.class);
                        return Arrays.stream(method.getParameterTypes()).map(Class::getSimpleName).toList()+"|"+publications;
                    }
                    return publications.toString();
                }
                try(DirectoryReader fresh=DirectoryReader.open(writer)){
                    return read(old,"a")+"|"+read(old,"c")+"|"+read(fresh,"a")+"|"+read(fresh,"c");
                }
            }
        }
    }
}
