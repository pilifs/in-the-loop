import org.jsoup.Jsoup;
import org.jsoup.nodes.FormElement;

public class TemplateField {
    public static void main(String[] args) {
        String page = """
            <form id="order">
              <template><input name="item" value="placeholder"></template>
              <input name="item" value="book">
            </form>""";
        FormElement form = (FormElement) Jsoup.parse(page).getElementById("order");
        System.out.println("the form sends " + form.formData());
    }
}
