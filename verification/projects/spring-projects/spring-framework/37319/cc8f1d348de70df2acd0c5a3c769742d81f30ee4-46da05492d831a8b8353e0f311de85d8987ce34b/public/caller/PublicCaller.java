import java.lang.annotation.*;
import java.lang.reflect.*;
import java.util.*;
import org.springframework.core.annotation.*;

public class PublicCaller {
    @Retention(RetentionPolicy.RUNTIME) @Target(ElementType.METHOD) public @interface Mark { String value(); }
    public static class Base { @Mark("base") public static void m() {} }
    public interface I { @Mark("i") static void m() {} }
    public interface J { @Mark("j") static void m() {} }
    public static class IJ extends Base implements I,J { public static void m() {} }
    public static class JI extends Base implements J,I { public static void m() {} }
    public static class Parent { @Mark("base") public void m() {} }
    public static class Ordinary extends Parent { @Override public void m() {} }
    static List<String> marks(Method m,MergedAnnotations.SearchStrategy strategy) {
        return MergedAnnotations.from(m,strategy).stream(Mark.class).map(a->a.getString("value")).toList();
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Method method=(q==2 ? JI.class : q==3 ? Ordinary.class : IJ.class).getDeclaredMethod("m");
        List<String> found=marks(method,q==4 ? MergedAnnotations.SearchStrategy.SUPERCLASS : MergedAnnotations.SearchStrategy.TYPE_HIERARCHY);
        return found+(q==4?"|"+marks(Base.class.getDeclaredMethod("m"),MergedAnnotations.SearchStrategy.DIRECT):"");
    }
}
