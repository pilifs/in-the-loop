import org.apache.commons.csv.CSVFormat;
import org.apache.logging.log4j.core.impl.Log4jLogEvent;
import org.apache.logging.log4j.core.layout.*;
import org.apache.logging.log4j.message.Message;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Object[] parameters=q==3?new Object[]{"A","B"}:q==2?new Object[0]:null;
        Message message=new Message() {
            public String getFormattedMessage(){return "plain";}
            public Object[] getParameters(){return parameters;}
            public Throwable getThrowable(){return null;}
        };
        AbstractCsvLayout layout=q==4?CsvParameterLayout.createLayout(CSVFormat.DEFAULT.withRecordSeparator("~"))
                :CsvParameterLayout.createDefaultLayout();
        try {
            String actual=layout.toSerializable(Log4jLogEvent.newBuilder().setMessage(message).build());
            String separator=layout.getFormat().getRecordSeparator();
            return q==4?actual:actual.equals((q==3?"A,B":"")+separator)+"|"+java.util.HexFormat.of().formatHex(actual.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        } catch(NullPointerException e){return e.getClass().getSimpleName();}
    }
}
