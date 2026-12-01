import java.io.*;
import java.nio.*;
import java.util.*;
import org.apache.parquet.*;
import org.apache.parquet.bytes.*;
import org.apache.parquet.column.*;
import org.apache.parquet.column.impl.*;
import org.apache.parquet.column.page.*;
import org.apache.parquet.column.values.rle.*;
import org.apache.parquet.io.api.*;
import org.apache.parquet.schema.*;

public class PublicCaller {
    static BytesInput levels(int a,int b) throws IOException {
        var writer=new RunLengthBitPackingHybridValuesWriter(1,8,128,new HeapByteBufferAllocator());
        try {writer.writeInteger(a);writer.writeInteger(b);return BytesInput.from(writer.getBytes().toByteArray());}
        finally {writer.close();}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        boolean repeated=q==4;
        MessageType type=MessageTypeParser.parseMessageType("message test { "+(repeated?"repeated":"required")+" double foo; }");
        List<DataPage> data=new ArrayList<>();
        for(int page=0;page<2;page++) {
            int first=12+2*(q==2?1-page:page);
            ByteBuffer doubles=ByteBuffer.allocate(16).order(ByteOrder.LITTLE_ENDIAN);
            doubles.putDouble(first+0.5);doubles.putDouble(first+1.5);
            BytesInput values=BytesInput.from(doubles.array());
            BytesInput bytes=repeated?BytesInput.concat(levels(0,1),levels(1,1),values):values;
            data.add(new DataPageV1(bytes,2,(int)bytes.size(),null,(q<=2)?Encoding.PLAIN:Encoding.RLE,Encoding.RLE,Encoding.PLAIN));
        }
        Iterator<DataPage> iterator=data.iterator();
        PageReader pages=new PageReader(){
            public long getTotalValueCount(){return 4;}
            public DictionaryPage readDictionaryPage(){return null;}
            public DataPage readPage(){return iterator.hasNext()?iterator.next():null;}
        };
        List<String> rows=new ArrayList<>();
        try {
            ColumnReader reader=new ColumnReaderImpl(type.getColumns().get(0),pages,new PrimitiveConverter(){},VersionParser.parse(Version.FULL_VERSION));
            for(int i=0;i<4;i++){
                rows.add(reader.getCurrentRepetitionLevel()+","+reader.getCurrentDefinitionLevel()+","+reader.getDouble());
                reader.consume();
            }
            return rows.toString();
        } catch(RuntimeException e) {
            boolean level=false;
            for(Throwable t=e;t!=null;t=t.getCause())for(StackTraceElement frame:t.getStackTrace())
                if(frame.getMethodName().equals("readInteger") || frame.getMethodName().equals("readPageV1")) level=true;
            return (level?"level-read":"other-error:"+e.getClass().getSimpleName())+"|"+rows;
        }
    }
}
