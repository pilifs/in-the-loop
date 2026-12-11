/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to You under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 *      https://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

import org.apache.commons.text.matcher.StringMatcher;

public final class PublicCaller {
    /**
     * Implements only the abstract overload, records the window it is handed and matches only inside it.
     */
    private static final class RecordingMatcher implements StringMatcher {

        private final char[] chars;
        private int lastBufferStart = -1;
        private int lastBufferEnd = -1;

        RecordingMatcher(final String str) {
            this.chars = str.toCharArray();
        }

        @Override
        public int isMatch(final char[] buffer, final int start, final int bufferStart, final int bufferEnd) {
            lastBufferStart = bufferStart;
            lastBufferEnd = bufferEnd;
            if (start < bufferStart || start + chars.length > bufferEnd) {
                return 0;
            }
            for (int i = 0; i < chars.length; i++) {
                if (buffer[start + i] != chars[i]) {
                    return 0;
                }
            }
            return chars.length;
        }

        @Override
        public int size() {
            return chars.length;
        }
    }

    public static boolean recordedWindow(int selector) {
        if (selector != 0) {
            throw new IllegalArgumentException("Expected selector zero");
        }
        final RecordingMatcher matcher = new RecordingMatcher("c");
        final int length = matcher.isMatch((CharSequence) "abcdef", 2, 1, 5);
        final int start = matcher.lastBufferStart;
        final int end = matcher.lastBufferEnd;
        return length == 1 && start == 1 && end == 5;
    }

    public static void main(String[] args) {
        System.out.println(recordedWindow(Integer.parseInt(args[0])));
    }

    public static String observe(String[] args) throws Exception {
        final RecordingMatcher matcher = new RecordingMatcher("c");
        final int length;
        switch (args[0]) {
        case "recorded-window":
            length = matcher.isMatch((CharSequence) "abcdef", 2, 1, 5);
            break;
        case "moved-position":
            length = matcher.isMatch((CharSequence) "abcdef", 3, 1, 5);
            break;
        case "builder":
            length = matcher.isMatch((CharSequence) new StringBuilder("abcdef"), 2, 1, 5);
            break;
        case "array-c":
            length = matcher.isMatch("abcdef".toCharArray(), 2, 1, 5);
            break;
        case "array-d":
            length = matcher.isMatch("abcdef".toCharArray(), 3, 1, 5);
            break;
        case "exterior-reads":
            return ReadWindow.observe(1, 3);
        case "whole-window":
            return ReadWindow.observe(0, 4);
        case "archive":
            return PackagedMatcherTest.invokeRegression();
        case "archive-control":
            return PackagedMatcherTest.member("StringMatcherFactoryTest.class");
        case "other-member":
            return PackagedMatcherTest.member("StringMatcherOnCharArrayTest.class");
        default:
            throw new IllegalArgumentException(args[0]);
        }
        return "(" + length + "," + matcher.lastBufferStart + "," + matcher.lastBufferEnd + ")";
    }
}
