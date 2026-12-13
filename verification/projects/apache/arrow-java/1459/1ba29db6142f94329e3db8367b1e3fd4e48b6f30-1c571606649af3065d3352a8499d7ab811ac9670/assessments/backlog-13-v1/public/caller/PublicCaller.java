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

public class PublicCaller {
    static class Statement implements PreparedStatement {
        final Schema schema = new Schema(List.of(
                new Field("text", FieldType.notNullable(new ArrowType.Utf8()), null),
                new Field("number", FieldType.notNullable(new ArrowType.Int(64, true)), null)));
        final boolean reject;
        final IllegalStateException denial = new IllegalStateException("Statement closed");
        VectorSchemaRoot offered;
        boolean closed;
        Statement(boolean reject) { this.reject = reject; }
        public FlightInfo executeQuery() { throw new UnsupportedOperationException(); }
        public long executeUpdate() { throw new UnsupportedOperationException(); }
        public Meta.StatementType getType() { return Meta.StatementType.SELECT; }
        public Schema getDataSetSchema() { return new Schema(List.of()); }
        public Schema getParameterSchema() { return schema; }
        public Boolean isUpdate() { return false; }
        public void setParameters(VectorSchemaRoot value) {
            offered = value;
            if (reject) throw denial;
        }
        public void close() {
            closed = true;
            if (!reject && offered != null) offered.close();
        }
    }

    public static String observe(String[] args) throws Exception {
        boolean reject = args[0].equals("reject");
        try (RootAllocator root = new RootAllocator();
             BufferAllocator child = root.newChildAllocator("binding", 0, 1L << 20)) {
            long baseline = child.getAllocatedMemory();
            Statement statement = new Statement(reject);
            AvaticaParameterBinder binder = new AvaticaParameterBinder(statement, child);
            String value;
            long outstanding;
            try {
                binder.bind(List.of(TypedValue.ofLocal(ColumnMetaData.Rep.STRING, "text"),
                        TypedValue.ofLocal(ColumnMetaData.Rep.LONG, 42L)));
                outstanding = child.getAllocatedMemory();
                value = statement.offered.getRowCount() + ":" + statement.offered.getVector(0).getObject(0)
                        + ":" + statement.offered.getVector(1).getObject(0);
            } catch (IllegalStateException failure) {
                outstanding = child.getAllocatedMemory();
                value = failure.getClass().getName() + ":" + failure.getMessage()
                        + ":same=" + (failure == statement.denial);
            }
            String instant = "child=" + child.getName() + " parentIsRoot=" + (child.getParentAllocator() == root)
                    + " distinct=" + (child != root) + " before=" + baseline + " atReturnOrThrow=" + outstanding
                    + " root=" + root.getAllocatedMemory() + " closed=" + statement.closed + " value=" + value;
            statement.close();
            long afterClose = child.getAllocatedMemory();
            // Only after both measurements, release the parent's rejected vectors for process hygiene.
            if (reject && afterClose > baseline) statement.offered.close();
            return instant + " afterStatement=" + afterClose + " afterCleanup=" + child.getAllocatedMemory();
        }
    }
}
