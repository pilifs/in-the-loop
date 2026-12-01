import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import org.apache.logging.log4j.core.appender.*;
import org.apache.logging.log4j.core.layout.PatternLayout;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Path dir=Files.createTempDirectory("manager-"), file=dir.resolve("events");
        try {
            if(q==3)Files.writeString(file,"X\n");
            if(q==5)Files.createFile(file);
            PatternLayout layout=PatternLayout.newBuilder().withCharset(StandardCharsets.UTF_8).setHeader("H\n").build();
            try(OutputStreamManager m=q==4 ? MemoryMappedFileManager.getFileManager(file.toString(),true,true,
                    4096,null,layout)
                    :RandomAccessFileManager.getFileManager(file.toString(),true,true,1024,null,layout,null)) {
                for(String value:q==2?new String[]{"B\n","A\n"}:new String[]{"A\n","B\n"}){
                    byte[] bytes=value.getBytes(StandardCharsets.UTF_8);m.writeBytes(bytes,0,bytes.length);
                }
            }
            return new String(Files.readAllBytes(file),StandardCharsets.UTF_8);
        } finally {Files.deleteIfExists(file);Files.delete(dir);}
    }
}
