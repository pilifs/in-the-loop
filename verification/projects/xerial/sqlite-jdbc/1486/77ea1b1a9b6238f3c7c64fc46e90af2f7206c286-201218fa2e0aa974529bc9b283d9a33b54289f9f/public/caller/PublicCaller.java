import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;

public class PublicCaller {
    private static String insert(Connection db, int id, byte[] data, int length) throws SQLException {
        try (PreparedStatement write = db.prepareStatement("insert into sample values (?,?)")) {
            write.setInt(1, id);
            InputStream stream = data == null ? null : new ByteArrayInputStream(data);
            try {
                write.setBinaryStream(2, stream, length);
            } catch (SQLException | RuntimeException failure) {
                db.rollback();
                return id + ":bind-" + failure.getClass().getName();
            }
            write.executeUpdate();
            db.commit();
            return id + ":committed";
        }
    }

    public static String observe(String[] args) throws Exception {
        Path db = Path.of("sample.db").toAbsolutePath();
        Class.forName("org.sqlite.JDBC");
        List<String> binds = new ArrayList<>();
        String nativeVersion;
        String driver;
        try (Connection writer = DriverManager.getConnection("jdbc:sqlite:" + db)) {
            driver = writer.getMetaData().getDriverVersion();
            writer.setAutoCommit(false);
            try (Statement setup = writer.createStatement()) {
                setup.execute("create table sample(id integer primary key, v blob)");
                try (ResultSet row = setup.executeQuery("select sqlite_version()")) {
                    row.next();
                    nativeVersion = row.getString(1);
                }
            }
            writer.commit();
            if (args[0].equals("nulls")) {
                binds.add(insert(writer, 1, null, 0));
                binds.add(insert(writer, 2, null, 1));
                binds.add(insert(writer, 5, null, -1));
            }
            binds.add(insert(writer, 3, new byte[0], 0));
            binds.add(insert(writer, 4, new byte[]{0x12, 0x34}, 2));
        }
        Process reader = new ProcessBuilder("/usr/bin/python3", "-I", "fixtures/readback.py", db.toString()).start();
        List<String> lines;
        try (var output = reader.inputReader(StandardCharsets.UTF_8)) {
            lines = output.lines().toList();
        }
        if (reader.waitFor() != 0 || lines.size() != 2) throw new IllegalStateException("independent database read failed");
        return "bind=" + String.join(",", binds) + "|rows=" + lines.get(0) + "|reader=" + lines.get(1)
            + "|native=" + nativeVersion + "|driver=" + driver + "|platform=" + System.getProperty("os.name")
            + "/" + System.getProperty("os.arch") + "|db=" + Base64.getEncoder().encodeToString(Files.readAllBytes(db));
    }
}
