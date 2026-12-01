import org.springframework.util.FileCopyUtils;
import java.nio.file.*;
import java.util.Arrays;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Path dir=Files.createTempDirectory("same-file");
        Path src=dir.resolve("src"); Files.write(src,new byte[]{65,0,66});
        Files.createDirectory(dir.resolve("sub"));
        Path dst=q==1?src:q==2?dir.resolve("sub/../src"):dir.resolve("dst");
        if(q==4){ Files.createLink(dst,src); if(!Files.isSameFile(src,dst)) return "different files"; }
        int n=FileCopyUtils.copy(src.toFile(),dst.toFile());
        return n+","+Arrays.toString(Files.readAllBytes(src))+","+Arrays.toString(Files.readAllBytes(dst));
    }
}
