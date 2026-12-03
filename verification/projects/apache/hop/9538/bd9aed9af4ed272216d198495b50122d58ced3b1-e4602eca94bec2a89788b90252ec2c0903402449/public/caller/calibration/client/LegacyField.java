package calibration.client;

import org.apache.hop.core.row.IValueMeta;
import org.apache.hop.core.row.value.ValueMetaBase;

public final class LegacyField {
    public static String open() {
        ValueMetaBase field = new ValueMetaBase("legacy", IValueMeta.TYPE_STRING);
        return field.getName() + "|" + field.getType();
    }
}
