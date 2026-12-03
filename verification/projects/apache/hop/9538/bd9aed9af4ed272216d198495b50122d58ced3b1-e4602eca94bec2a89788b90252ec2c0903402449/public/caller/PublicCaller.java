import calibration.client.LegacyField;
import org.apache.hop.core.plugins.PluginRegistry;
import org.apache.hop.core.row.IValueMeta;
import org.apache.hop.core.row.value.ValueMetaFactory;
import org.apache.hop.core.row.value.ValueMetaPlugin;
import org.apache.hop.core.row.value.ValueMetaString;
import org.apache.hop.core.row.value.ValueMetaPluginType;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        if (args[0].equals("legacy")) return LegacyField.open();
        PluginRegistry registry = PluginRegistry.getInstance();
        registry.registerPluginType(ValueMetaPluginType.class);
        registry.registerPluginClass(ValueMetaString.class.getName(), ValueMetaPluginType.class, ValueMetaPlugin.class);
        IValueMeta value = ValueMetaFactory.createValueMeta("factory", IValueMeta.TYPE_STRING);
        return value.getName() + "|" + value.getType();
    }
}
