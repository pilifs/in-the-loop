import java.nio.charset.StandardCharsets;
import org.apache.commons.compress.archivers.zip.ZipArchiveEntry;
import org.apache.commons.compress.archivers.zip.ZipArchiveOutputStream;
import org.apache.commons.compress.archivers.zip.ZipFile;
import org.apache.commons.compress.utils.SeekableInMemoryByteChannel;

public class LostPreamble {
    static void show(String how, byte[] archive) throws Exception {
        try (ZipFile zip = ZipFile.builder().setSeekableByteChannel(new SeekableInMemoryByteChannel(archive)).get()) {
            var before = zip.getContentBeforeFirstLocalFileHeader();
            System.out.println(how + ": the first entry is at " + zip.getFirstLocalFileHeaderOffset() + ", before it: "
                    + (before == null ? null : new String(before.readAllBytes(), StandardCharsets.US_ASCII)));
        }
    }

    static byte[] zip(byte[] preamble) throws Exception {
        var bytes = new java.io.ByteArrayOutputStream();
        try (ZipArchiveOutputStream out = new ZipArchiveOutputStream(bytes)) {
            out.writePreamble(preamble);
            out.putArchiveEntry(new ZipArchiveEntry("a.txt"));
            out.write(1);
            out.closeArchiveEntry();
        }
        return bytes.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        byte[] preamble = "#!/bin/sh".getBytes(StandardCharsets.US_ASCII), plain = zip(new byte[0]);
        byte[] joined = new byte[preamble.length + plain.length];
        System.arraycopy(preamble, 0, joined, 0, preamble.length);
        System.arraycopy(plain, 0, joined, preamble.length, plain.length);
        show("put in front of the file", joined);
        show("written by writePreamble", zip(preamble));
    }
}
