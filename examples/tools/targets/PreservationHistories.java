import java.io.OutputStream;
import java.lang.reflect.Array;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Map;

/** Bounded public histories. Every inspection uses the live receiver, argument or independently owned view. */
public final class PreservationHistories {
    private PreservationHistories() {}

    private static Object function(Class<?> type, java.util.function.Function<Object[], Object> action) {
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (proxy, method, args) -> {
            if (method.getDeclaringClass() == Object.class) {
                if (method.getName().equals("hashCode")) return System.identityHashCode(proxy);
                if (method.getName().equals("equals")) return proxy == args[0];
                return type.getName();
            }
            return action.apply(args);
        });
    }

    private static Object invoke(Method method, Object receiver, Object... args) throws Exception {
        try {
            return method.invoke(receiver, args);
        } catch (InvocationTargetException error) {
            return "throws " + error.getCause().getClass().getName();
        }
    }

    @SuppressWarnings("unchecked")
    static void indexedCollection(Class<?> owner, Method target) throws Exception {
        Method factory = null, rebuild = null;
        for (Method m : owner.getMethods()) {
            Class<?>[] p = m.getParameterTypes();
            if (Modifier.isStatic(m.getModifiers()) && owner.isAssignableFrom(m.getReturnType())
                    && m.getName().startsWith("unique") && p.length == 2
                    && Collection.class.isAssignableFrom(p[0]) && p[1].isInterface()) {
                if (factory != null) throw new IllegalArgumentException("ambiguous unique view factory");
                factory = m;
            }
            if (m.getParameterCount() == 0 && (m.getName().equals("reindex") || m.getName().equals("rebuild"))) {
                if (rebuild != null) throw new IllegalArgumentException("ambiguous public rebuild");
                rebuild = m;
            }
        }
        if (factory == null || rebuild == null) throw new IllegalArgumentException("missing public view or rebuild");
        Method lookup = owner.getMethod("get", Object.class);
        for (String second : new String[]{"b", "cc"}) {
            List<String> backing = new ArrayList<>();
            Object view = factory.invoke(null, backing, function(factory.getParameterTypes()[1], a -> ((String)a[0]).length()));
            target.invoke(view, "a");
            Object outcome = invoke(target, view, second);
            List<String> after = new ArrayList<>(backing);
            Object key = invoke(lookup, view, 1);
            Object rebuilt = invoke(rebuild, view);
            PreservationProbe.emit(second,outcome,key,after,rebuilt);
        }
    }

    private static byte[] bytes(Object receiver) throws Exception {
        try {
            return (byte[])receiver.getClass().getMethod("toByteArray").invoke(receiver);
        } catch (NoSuchMethodException absent) {
            byte[] buffer=null;
            for(java.lang.reflect.Field f:receiver.getClass().getFields()) {
                if(f.getType()==byte[].class && !Modifier.isStatic(f.getModifiers())) {
                    if(buffer!=null) throw new IllegalArgumentException("two public backing arrays");
                    buffer=(byte[])f.get(receiver);
                }
            }
            if(buffer==null) throw new IllegalArgumentException("missing public byte view");
            int length=receiver.getClass().getField("length").getInt(receiver);
            return Arrays.copyOf(buffer,length);
        }
    }

    static void seekableStream(Class<?> owner, Method target) throws Exception {
        Method seek=owner.getMethod("position",long.class), tell=owner.getMethod("position");
        for (boolean overwrite : new boolean[]{false,true}) {
            OutputStream out=(OutputStream)owner.getConstructor().newInstance();
            byte[] first={1,2,3,4,5}, second={8,9,7};
            target.invoke(out,first,0,first.length);
            if(overwrite) seek.invoke(out,0L);
            target.invoke(out,second,0,second.length);
            byte[] initial=bytes(out);
            Object position=tell.invoke(out);
            out.write(6);
            PreservationProbe.emit(overwrite,initial,position,bytes(out));
        }
    }

    @SuppressWarnings("unchecked")
    static void throwingUpdate(Class<?> owner, Method target) throws Exception {
        Class<?>[] p=target.getParameterTypes();
        for(String mode:new String[]{"reject","ordinary","collision"}) {
            Map<Object,Object> map=(Map<Object,Object>)owner.getConstructor().newInstance();
            // Distinct strings with equal hash codes exercise an occupied collision bucket.
            if(mode.equals("collision")) map.put("BB", 19);
            Object initial=function(p[1], a -> 7);
            Object change=function(p[2], a -> {
                if(!mode.equals("ordinary")) throw new IllegalStateException("declined");
                return ((Number)a[0]).intValue()+1;
            });
            Object first=invoke(target,map,"Aa",initial,change);
            boolean present=map.containsKey("Aa");
            int size=map.size();
            List<String> entries=new ArrayList<>();
            for(Object k:map.keySet()) entries.add(String.valueOf(k));
            java.util.Collections.sort(entries);
            Object retry=invoke(target,map,"Aa",initial,function(p[2], a -> ((Number)a[0]).intValue()+1));
            PreservationProbe.emit(mode,first,size,entries,present,retry,map.get("BB"));
        }
    }

    static void polygonBounds(Method target) throws Exception {
        Class<?> polygon=target.getParameterTypes()[0];
        Method bounds=polygon.getMethod("getBoundingRectangle"), vertices=polygon.getMethod("getVertices");
        for(boolean reuse:new boolean[]{false,true}) {
            Object subject=polygon.getConstructor(float[].class).newInstance((Object)new float[]{1,2,1,5,3,5,3,2});
            Object clip=polygon.getConstructor(float[].class).newInstance((Object)new float[]{0,0,0,10,10,10,10,0});
            Object out=reuse?polygon.getConstructor(float[].class).newInstance((Object)new float[]{-4,-4,-4,-2,-2,-2,-2,-4})
                            :polygon.getConstructor().newInstance();
            if(reuse) bounds.invoke(out);
            Object returned=target.invoke(null,subject,clip,out);
            float[] points=(float[])vertices.invoke(out);
            if(points.length==0 || points.length%2!=0) throw new IllegalArgumentException("no polygon on this history");
            float x0=points[0],x1=x0,y0=points[1],y1=y0;
            for(int i=2;i<points.length;i+=2) {
                x0=Math.min(x0,points[i]);x1=Math.max(x1,points[i]);
                y0=Math.min(y0,points[i+1]);y1=Math.max(y1,points[i+1]);
            }
            Object rect=bounds.invoke(out);
            float[] actual=new float[4];
            int n=0;
            for(String f:new String[]{"x","y","width","height"}) actual[n++]=rect.getClass().getField(f).getFloat(rect);
            float[] expected={x0,y0,x1-x0,y1-y0};
            PreservationProbe.emit(reuse,returned,points,actual,expected,Arrays.equals(actual,expected));
        }
    }
}
