import org.apache.commons.imaging.Imaging;

public class ImageNames {
    public static void main(String[] args) {
        for (String name : new String[] {"photo.png", "photo.txt", "mexico", "topic", "notes.epic"}) {
            System.out.println(name + ": " + Imaging.hasImageFileExtension(name));
        }
    }
}
