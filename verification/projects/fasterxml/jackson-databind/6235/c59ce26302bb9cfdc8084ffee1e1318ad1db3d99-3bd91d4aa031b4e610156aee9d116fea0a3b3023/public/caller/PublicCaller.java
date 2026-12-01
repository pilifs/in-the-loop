import java.util.*;
import java.time.Month;
import com.fasterxml.jackson.annotation.JsonFormat;
import tools.jackson.databind.*;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.cfg.DateTimeFeature;
import tools.jackson.databind.jsonFormatVisitors.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        var builder=JsonMapper.builder().defaultLocale(Locale.FRENCH).disable(DateTimeFeature.ONE_BASED_MONTHS);
        if(q!=3)builder.withConfigOverride(Month.class,o->o.setFormat(JsonFormat.Value.forShape(JsonFormat.Shape.STRING)));
        JsonMapper mapper=builder.build();
        if(q==4) {
            List<String> visits=new ArrayList<>();
            mapper.acceptJsonFormatVisitor(Month.class,new JsonFormatVisitorWrapper.Base() {
                public JsonStringFormatVisitor expectStringFormat(JavaType type) {
                    return new JsonStringFormatVisitor.Base() {
                        public void format(JsonValueFormat format) { visits.add(format.toString()); }
                        public void enumTypes(Set<String> values) { visits.addAll(values); }
                    };
                }
            });
            return visits.toString();
        }
        Month[] input=q==2?new Month[]{Month.DECEMBER,Month.JANUARY}:new Month[]{Month.JANUARY,Month.DECEMBER};
        String json=mapper.writeValueAsString(input);
        return json+"|"+Arrays.toString(mapper.readValue(json,Month[].class));
    }
}
