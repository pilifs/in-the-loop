import java.util.List;
import org.apache.arrow.driver.jdbc.client.ArrowFlightSqlClientHandler.PreparedStatement;
import org.apache.arrow.driver.jdbc.utils.AvaticaParameterBinder;
import org.apache.arrow.flight.FlightInfo;
import org.apache.arrow.memory.*;
import org.apache.arrow.vector.*;
import org.apache.arrow.vector.types.pojo.*;
import org.apache.calcite.avatica.ColumnMetaData;
import org.apache.calcite.avatica.Meta;
import org.apache.calcite.avatica.remote.TypedValue;

public class SuccessfulHandoff {
    static class Statement implements PreparedStatement {
        final Schema schema = new Schema(List.of(new Field("text", FieldType.notNullable(new ArrowType.Utf8()), null)));
        VectorSchemaRoot received;
        public FlightInfo executeQuery() { throw new UnsupportedOperationException(); }
        public long executeUpdate() { throw new UnsupportedOperationException(); }
        public Meta.StatementType getType() { return Meta.StatementType.SELECT; }
        public Schema getDataSetSchema() { return new Schema(List.of()); }
        public Schema getParameterSchema() { return schema; }
        public Boolean isUpdate() { return false; }
        public void setParameters(VectorSchemaRoot value) { received = value; }
        public void close() { if (received != null) received.close(); }
    }

    public static void main(String[] args) throws Exception {
        try (var root = new RootAllocator(); var child = root.newChildAllocator("normal-handoff", 0, 1L << 20)) {
            long before = child.getAllocatedMemory();
            Statement statement = new Statement();
            try {
                new AvaticaParameterBinder(statement, child).bind(List.of(TypedValue.ofLocal(ColumnMetaData.Rep.STRING, "observed")));
                System.out.println("rows\t" + statement.received.getRowCount());
                System.out.println("value\t" + statement.received.getVector(0).getObject(0));
                System.out.println("liveBytes\t" + child.getAllocatedMemory());
            } finally {
                statement.close();
            }
            System.out.println("before\t" + before);
            System.out.println("afterClose\t" + child.getAllocatedMemory());
            System.out.println("allocator\t" + child.getClass().getName());
            System.out.println("managerSetting\t" + System.getProperty("arrow.allocation.manager.type"));
        }
    }
}
