import org.apache.commons.imaging.common.Allocator;

public class DocumentedLimit {
    public static void main(String[] args) {
        System.setProperty("org.apache.commons.imaging.common.mylzw.AllocationChecker", "32");
        System.out.println("limit 32, allocated " + Allocator.byteArray(33).length);
    }
}
