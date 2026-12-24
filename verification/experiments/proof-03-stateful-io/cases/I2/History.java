import java.io.IOException;
import org.apache.commons.io.input.CharacterFilterReader;

/** I2, any number of operations: the relation that carries I1 asked of another wrapper. */
public class History {
    /** I2.9: with nothing to discard, any number of single reads hand out each unit of the source in turn, and then its end. */
    public static boolean reads(int length, int steps) throws IOException {
        Positions base = new Positions(length, 1);
        CharacterFilterReader in = new CharacterFilterReader(base, -2);
        Cursor account = new Cursor(0, length);
        for (int i = 0; i < steps; i++) {
            if (in.read() != (account.atEnd() ? -1 : (char) account.at)) return false;
            if (!account.atEnd()) account.advance(1);
            if (base.at != account.at) return false;
        }
        return true;
    }
}
