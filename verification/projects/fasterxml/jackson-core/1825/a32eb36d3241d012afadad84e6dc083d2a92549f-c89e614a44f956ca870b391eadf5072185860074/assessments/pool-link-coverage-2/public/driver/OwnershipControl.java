import static org.intheloop.controls.Grid.fields;
import static org.intheloop.controls.Grid.row;

public final class OwnershipControl {
    public static void main(String[] args) {
        row(0, fields("release", 1),
                fields("linked", PublicCaller.observe(new String[]{"q1"}),
                       "empty", PublicCaller.observe(new String[]{"q3"}),
                       "storage", PublicCaller.observe(new String[]{"q5"})),
                fields("linked", LinkedRelease.firstRelease(0)));
    }
}
