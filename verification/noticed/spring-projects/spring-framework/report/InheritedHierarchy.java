import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.ContextHierarchy;
import org.springframework.test.context.TestContextManager;
import org.springframework.test.context.bean.override.convention.TestBean;

public class InheritedHierarchy {
    @Configuration
    static class Parent {
        @Bean
        Number answer() {
            return 1;
        }
    }

    @Configuration
    static class Child { }

    static class Direct {
        @ContextHierarchy({@ContextConfiguration(classes = Parent.class, name = "parent"), @ContextConfiguration(classes = Child.class, name = "child")})
        static class Test {
            @TestBean(contextName = "parent")
            Number answer;

            static Number answer() {
                return 42;
            }
        }
    }

    @ContextHierarchy({@ContextConfiguration(classes = Parent.class, name = "parent"), @ContextConfiguration(classes = Child.class, name = "child")})
    static class Base { }

    static class Inherited extends Base {
        @TestBean(contextName = "parent")
        Number answer;

        static Number answer() {
            return 42;
        }
    }

    public static void main(String[] args) throws Exception {
        var direct = new Direct.Test();
        new TestContextManager(Direct.Test.class).prepareTestInstance(direct);
        System.out.println("@ContextHierarchy on the test: " + direct.answer);
        try {
            var inherited = new Inherited();
            new TestContextManager(Inherited.class).prepareTestInstance(inherited);
            System.out.println("@ContextHierarchy on its superclass: " + inherited.answer);
        } catch (IllegalStateException e) {
            System.out.println("@ContextHierarchy on its superclass: " + e.getMessage());
        }
    }
}
