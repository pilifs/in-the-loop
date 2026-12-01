import java.lang.reflect.Method;
import java.util.*;
import java.nio.file.Files;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.parquet.example.data.*;
import org.apache.parquet.example.data.simple.*;
import org.apache.parquet.hadoop.*;
import org.apache.parquet.hadoop.example.*;
import org.apache.parquet.hadoop.rewrite.*;
import org.apache.parquet.hadoop.util.HadoopInputFile;
import org.apache.parquet.schema.*;

public class PublicCaller {
    static String describe(PrimitiveType p){
        var decimal=(LogicalTypeAnnotation.DecimalLogicalTypeAnnotation)p.getLogicalTypeAnnotation();
        return p.getName()+"|"+p.getRepetition()+"|"+p.getPrimitiveTypeName()+"|"+p.getTypeLength()+"|"+decimal.getPrecision()+","+decimal.getScale()
                +"|"+p.columnOrder().equals(ColumnOrder.undefined())+"|"+p.getId().intValue();
    }
    static String rewrite() throws Exception {
        java.nio.file.Path dir=Files.createTempDirectory("rewrite-");
        Path in=new Path(dir.resolve("input.parquet").toUri()),out=new Path(dir.resolve("output.parquet").toUri());
        Configuration conf=new Configuration();MessageType schema=MessageTypeParser.parseMessageType("message m { optional binary s (STRING); optional int32 n; }");
        try {
            try(ParquetWriter<Group> w=ExampleParquetWriter.builder(in).withConf(conf).withType(schema).build()){
                w.write(new SimpleGroupFactory(schema).newGroup().append("s","hi").append("n",7));
            }
            try(ParquetRewriter writer=new ParquetRewriter(new RewriteOptions.Builder(conf,in,out).renameColumns(Map.of("s","t")).build())){
                writer.processBlocks();
            }
            try(ParquetFileReader footer=ParquetFileReader.open(HadoopInputFile.fromPath(out,conf));
                ParquetReader<Group> data=ParquetReader.builder(new GroupReadSupport(),out).withConf(conf).build()){
                MessageType t=footer.getFooter().getFileMetaData().getSchema();Group row=data.read();
                return t.getFields().stream().map(Type::getName).toList()+"|"+t.getType("t").getLogicalTypeAnnotation()
                        +"|"+row.getString("t",0)+"|"+row.getInteger("n",0)+"|"+(data.read()==null);
            }
        } finally {
            try(var files=Files.walk(dir)){for(var path:files.sorted(Comparator.reverseOrder()).toList())Files.delete(path);}
        }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==4)return rewrite();
        PrimitiveType field=Types.optional(PrimitiveType.PrimitiveTypeName.FIXED_LEN_BYTE_ARRAY).length(4)
                .as(LogicalTypeAnnotation.decimalType(2,8)).columnOrder(ColumnOrder.undefined()).id(17).named("amount");
        if(q==3)return describe(field);
        Method rename;
        try{rename=Type.class.getMethod("withName",String.class);}
        catch(NoSuchMethodException e){return "absent|"+(q==5?"group":describe(field));}
        if(q==5) {
            List<Type> children=new ArrayList<>();children.add(Types.optional(PrimitiveType.PrimitiveTypeName.INT32).named("a"));
            GroupType group=new GroupType(Type.Repetition.OPTIONAL,"before",children);
            GroupType renamed=(GroupType)rename.invoke(group,"after");
            children.add(Types.optional(PrimitiveType.PrimitiveTypeName.INT32).named("b"));
            return renamed.getFieldCount()+"|"+renamed.getFields().stream().map(Type::getName).toList()+"|"+renamed.containsField("b");
        }
        PrimitiveType result=(PrimitiveType)rename.invoke(field,q==2?"gross":"total");
        return describe(result)+"|"+field.getName();
    }
}
