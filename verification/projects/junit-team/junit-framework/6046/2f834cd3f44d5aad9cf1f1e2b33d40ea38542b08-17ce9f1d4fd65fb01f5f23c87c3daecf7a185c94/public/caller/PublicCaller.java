import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.LauncherConstants;
import java.nio.file.*;
import java.security.*;

public class PublicCaller {
    public static class Draws extends SecureRandomSpi {
        static long[] sequence; static int bytes;
        final SecureRandom normal;
        public Draws(){try{normal=SecureRandom.getInstance("SHA1PRNG","SUN");}catch(Exception e){throw new IllegalStateException(e);}}
        protected void engineSetSeed(byte[] seed){normal.setSeed(seed);}
        protected void engineNextBytes(byte[] result){
            boolean expansion=StackWalker.getInstance().walk(frames->frames.anyMatch(f->f.getClassName().equals("org.junit.platform.launcher.listeners.OutputDir")&&f.getMethodName().equals("positiveLong")));
            if(!expansion){normal.nextBytes(result);return;}
            for(int i=0;i<result.length;i++){long n=sequence[bytes/8];result[i]=(byte)(n >>> ((7-bytes%8)*8));bytes++;}
        }
        protected byte[] engineGenerateSeed(int size){return normal.generateSeed(size);}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Path root=Files.createTempDirectory("junit-output");
        Provider provider=new Provider("FixtureDraws","1.0","Isolated directory formatting fixture"){};
        provider.put("SecureRandom.FixtureDraws",Draws.class.getName());
        long[] seq=q==2?new long[]{29,17}:new long[]{17,29};Draws.sequence=seq;Draws.bytes=0;
        Security.insertProviderAt(provider,1);
        try {
            if(q==6){
                String template=root.resolve("owned-{uniqueNumber}").toString();
                Path first=LauncherDiscoveryRequestBuilder.request().configurationParameter(LauncherConstants.OUTPUT_DIR_PROPERTY_NAME,template).build().getOutputDirectoryCreator().getRootDirectory();
                Files.writeString(first.resolve("own-marker"),"local fixture");
                Path second=LauncherDiscoveryRequestBuilder.request().configurationParameter(LauncherConstants.OUTPUT_DIR_PROPERTY_NAME,template).build().getOutputDirectoryCreator().getRootDirectory();
                return root.relativize(first)+","+root.relativize(second)+","+!first.equals(second)+","+Files.isDirectory(second)+","+Files.exists(second.resolve("own-marker"));
            }
            String path=q==3?"left/right-$literal":"left-{uniqueNumber}/right-{uniqueNumber}-$literal";
            var selector=LauncherDiscoveryRequestBuilder.request().configurationParameter(LauncherConstants.OUTPUT_DIR_PROPERTY_NAME,root.resolve(path).toString()).build().getOutputDirectoryCreator();
            Path first=selector.getRootDirectory();String result=root.relativize(first)+","+Files.isDirectory(first)+","+(Draws.bytes/8);
            if(q==4){Files.writeString(first.resolve("marker"),"owned fixture");Path second=selector.getRootDirectory();
                result+=","+first.equals(second)+","+Files.readString(second.resolve("marker"))+","+(Draws.bytes/8);}
            return result;
        } finally {Security.removeProvider(provider.getName());}
    }
}
