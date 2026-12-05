package com.fasterxml.jackson.core;

import java.io.ByteArrayInputStream;
import java.io.DataInput;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.StringReader;

public final class M03 {
    public static boolean property(boolean dataInput) {
        JsonFactory factory = new JsonFactory();
        factory.setErrorReportConfiguration(
                ErrorReportConfiguration.builder().maxErrorTokenLength(8).build());
        try {
            JsonParser parser;
            if (dataInput) {
                DataInput source = new DataInputStream(new ByteArrayInputStream(
                        new byte[] {'[', 't', 'r', 'u', 'e', ']'}));
                parser = factory.createParser(source);
            } else {
                parser = factory.createParser(new StringReader("[true]"));
            }
            JsonToken start;
            JsonToken value;
            JsonToken end;
            try {
                start = parser.nextToken();
                value = parser.nextToken();
                end = parser.nextToken();
            } finally {
                parser.close();
            }
            return factory._errorReportConfiguration.getMaxErrorTokenLength() == 8
                    && start == JsonToken.START_ARRAY && value == JsonToken.VALUE_TRUE
                    && end == JsonToken.END_ARRAY && parser.isClosed();
        } catch (IOException invalidOrdinaryParse) {
            return false;
        }
    }

    public static void check(boolean dataInput) {
        boolean result = property(dataInput);
        assert result;
    }

    public static void falseControl(boolean dataInput) {
        property(dataInput);
        assert false;
    }

    public static void main(String[] args) {
        for (boolean dataInput : new boolean[] {false, true}) {
            System.out.println("dataInput=" + dataInput + " validTokensLimitAndClose=" + property(dataInput));
        }
    }
}
