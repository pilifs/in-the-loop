import java.io.*;
import java.util.*;
import org.apache.parquet.column.page.PageReadStore;
import org.apache.parquet.example.data.*;
import org.apache.parquet.example.data.simple.*;
import org.apache.parquet.example.data.simple.convert.GroupRecordConverter;
import org.apache.parquet.hadoop.*;
import org.apache.parquet.hadoop.example.*;
import org.apache.parquet.io.*;
import org.apache.parquet.schema.*;

public class PublicCaller {
    static String size(ParquetWriter<?> writer,int length) {
        try {long n=writer.getDataSize();return n==length?"exact":"size "+n+" vs "+length;}
        catch(Exception e){return e.getClass().getSimpleName();}
    }
    static final class Memory implements OutputFile {
        final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        public boolean supportsBlockSize(){return false;} public long defaultBlockSize(){return 0;}
        public PositionOutputStream create(long hint){ return createOrOverwrite(hint); }
        public PositionOutputStream createOrOverwrite(long hint){
            bytes.reset();
            return new PositionOutputStream(){
                boolean closed;
                public long getPos() throws IOException {if(closed)throw new IOException("closed");return bytes.size();}
                public void write(int b){bytes.write(b);}
                public void write(byte[] b,int off,int len){bytes.write(b,off,len);}
                public void close(){closed=true;}
            };
        }
    }
    static InputFile input(byte[] data){
        return new InputFile(){
            public long getLength(){return data.length;}
            public SeekableInputStream newStream(){
                ByteArrayInputStream bytes=new ByteArrayInputStream(data);
                return new DelegatingSeekableInputStream(bytes){
                    public long getPos(){return data.length-bytes.available();}
                    public void seek(long pos) throws IOException{
                        if(pos<0||pos>data.length)throw new EOFException();
                        bytes.reset();bytes.skipNBytes(pos);
                    }
                };
            }
        };
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        MessageType schema=MessageTypeParser.parseMessageType("message rows { required int32 value; }");
        Memory file=new Memory();
        ParquetWriter<Group> writer=ExampleParquetWriter.builder(file).withType(schema).build();
        if(q==3){try{return String.valueOf(writer.getDataSize());}finally{writer.close();}}
        SimpleGroupFactory factory=new SimpleGroupFactory(schema);
        for(int n:q==2?new int[]{8,3}:new int[]{3,8})writer.write(factory.newGroup().append("value",n));
        writer.close();
        byte[] first=file.bytes.toByteArray();
        String size=size(writer,first.length);
        if(q==4)writer.close();
        byte[] snapshot=file.bytes.toByteArray();
        List<Integer> values=new ArrayList<>();
        try(ParquetFileReader r=ParquetFileReader.open(input(snapshot))){long count=r.getRecordCount();
            PageReadStore pages;
            while((pages=r.readNextRowGroup())!=null){
                var reader=new ColumnIOFactory().getColumnIO(schema).getRecordReader(pages,new GroupRecordConverter(schema));
                for(long i=0;i<pages.getRowCount();i++)values.add(reader.read().getInteger("value",0));
            }
            return size+"|"+values+(q==4?"|"+size(writer,snapshot.length)+"|"+count+"|"+Arrays.equals(first,snapshot):"");
        }
    }
}
