package study;

import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReference;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class BootstrapControl {
    public static boolean applicationOnlyMiss() {
        try {
            Class.forName("study.BootstrapControl", false, null);
            return false;
        } catch (ClassNotFoundException expected) {
            return true;
        }
    }

    public static boolean presentString() throws ClassNotFoundException {
        return Class.forName("java.lang.String", false, null) == String.class;
    }

    public static boolean initializingLookup() {
        try {
            Class.forName("study.BootstrapControl", true, null);
            return false;
        } catch (ClassNotFoundException expected) {
            return true;
        }
    }

    public static boolean hasDiagnostic() {
        try {
            Class.forName("study.BootstrapControl", false, null);
            return false;
        } catch (ClassNotFoundException missing) {
            return missing.getMessage() != null;
        }
    }

    public static void main(String[] args) throws Exception {
        String binary = args[0];
        String resource = binary.replace('.', '/') + ".class";
        int modules = 0;
        for (ModuleReference module : ModuleFinder.ofSystem().findAll()) {
            try (var reader = module.open()) {
                if (reader.find(resource).isPresent()) modules++;
            }
        }
        System.out.println("candidateModules=" + modules);
        try {
            System.out.println("candidateLookup=" + Class.forName(binary, false, null).getName());
        } catch (ClassNotFoundException missing) {
            System.out.println("candidateLookup=" + missing.getClass().getName());
        }
        System.out.println("plainStartup=" + (System.getSecurityManager() == null));
        System.out.println("stringModule=" + String.class.getModule().getName());
        try (var bytes = Class.class.getResourceAsStream("Class.class")) {
            System.out.println("classSha256=" + HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes.readAllBytes())));
        }
        System.out.println("applicationVisible=" + (Class.forName(BootstrapControl.class.getName()) == BootstrapControl.class));
        System.out.println("applicationOnlyMiss=" + applicationOnlyMiss());
        System.out.println("presentString=" + presentString());
        System.out.println("initializingLookup=" + initializingLookup());
        System.out.println("hasDiagnostic=" + hasDiagnostic());
    }
}
