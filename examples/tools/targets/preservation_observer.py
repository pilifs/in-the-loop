"""Generate a bounded original-JVM caller using an admitted input shape and nominated public effects."""
import json
import re

from targets import runtime_jar

IDENT = re.compile(r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*\Z", re.ASCII)


def public_counter(view, owner):
    """A public int field incremented on the actual Supplier.get path; ambiguous counters stay open."""
    from targets.change_inventory import instructions
    selected = view.winners.get(owner)
    if not selected:
        return None
    data = selected[1].data
    fields = {}
    pool, methods, _ = runtime_jar._declarations(data, with_code=True, field_declarations=fields)
    found = set()
    for (name, _), (_, code, _) in methods.items():
        if name != "get" or not code:
            continue
        ops = list(instructions(code))
        for i in range(len(ops)-3):
            read, one, add, write = ops[i:i+4]
            if [op for _,op in (read,one,add,write)] != [0xb4,0x04,0x60,0xb5]:
                continue
            indexes = [int.from_bytes(code[pc+1:pc+3], "big") for pc,_ in (read,write)]
            if indexes[0] != indexes[1]:
                continue
            own, field, desc = runtime_jar._member_ref(pool, pool[indexes[0]][1])
            declaration = fields.get((field,desc))
            if own == owner and desc == "I" and declaration and declaration[0] & 1:
                found.add(field)
    return next(iter(found)) if len(found) == 1 else None


def input_shape(views, owner, name, desc):
    """Choose a supported public input shape from the deployed signature, without an observer or predicted values."""
    params = runtime_jar._parameter_types(desc)
    result = desc.split(")")[1]
    method_names = {method for method, _ in views["old"].winners[runtime_jar.internal(owner)][1].methods()}
    if len(params) == 2 and params[0] == "Ljava/util/Optional;" and params[1].startswith("L"):
        return "optional supplier"
    if params == ["[I","[I"]:
        return "two integer array roots"
    if params == ["[Ljava/lang/Object;","[Ljava/lang/String;"]:
        return "reference array copy"
    if params == ["I"] and result == "I" and {"size","at"} <= method_names:
        return "bounded receiver history"
    if params == ["I"] and result.startswith("L"):
        return "resource masks"
    if params == ["I","J","J"] and result == "J":
        return "bounded delay"
    if len(params) == 3 and len(set(params)) == 1 and result == "Z" and params[0].startswith("L"):
        return "polygon bounds"
    if params == ["[B","I","I"] and "position" in method_names:
        return "seekable output"
    if params == ["Ljava/lang/Object;"] and result == "Z" and method_names.intersection({"reindex","rebuild"}):
        return "indexed collection"
    if len(params) == 3 and name == "updateValue" and all(t.startswith("L") for t in params):
        return "throwing map update"
    raise ValueError("no generated observer for this public signature")


def outcome_fields(view, owner):
    fields = {}
    runtime_jar._declarations(view.winners[owner][1].data, field_declarations=fields)
    arrays = [n for (n,d),flags in fields.items() if flags & 1 and d=="[Ljava/lang/String;"]
    failures = [n for (n,d),flags in fields.items() if flags & 1 and d.startswith("L")]
    if len(arrays) != 1 or len(failures) != 1:
        raise ValueError("ambiguous ordered event or exception readback")
    return arrays[0],failures[0]


def generate(views, entry, domain, selected):
    owner, name, descriptor = runtime_jar.parse_target(entry)
    owner = owner.replace("/", ".")
    if not IDENT.fullmatch(owner) or not IDENT.fullmatch(name):
        raise ValueError("entry cannot be spelled as a public Java call")
    call = owner + "." + name
    params = runtime_jar._parameter_types(descriptor)
    family = input_shape(views, owner, name, descriptor)
    effects = {r["observation"] for r in selected if r["selected"] and entry in r["publicEntries"]}
    if not effects:
        raise ValueError("no nominated observation reaches the selected public entry")
    params_text = json.dumps(domain, sort_keys=True, separators=(",",":"))
    if family == "optional supplier" and params[0] == "Ljava/util/Optional;" and len(params) == 2:
        supplier = params[1][1:-1]
        fields = [public_counter(v,supplier) for v in views.values()]
        if "callback count and order" not in effects or not fields[0] or len(set(fields)) != 1:
            raise ValueError("the supplied callback lacks a common public count readback")
        typ, field = supplier.replace("/", "."), fields[0]
        if not IDENT.fullmatch(typ) or not IDENT.fullmatch(field):
            raise ValueError("unspellable supplier or counter")
        values = ", ".join("null" if v is None else str(int(v)) for v in domain["values"])
        body = f"""
        for (Integer input : new Integer[]{{{values}}}) {{
            {typ} supplier = new {typ}();
            int initial = supplier.{field};
            int result = {call}(Optional.ofNullable(input), supplier);
            emit(input, result, supplier.{field} - initial);
        }}"""
        columns = ["input","return","callback count"]
    elif family == "two integer array roots" and params == ["[I","[I"] and "argument post-state" in effects:
        if domain["maxLength"] != 2 or domain["cells"] != [0,1] or domain.get("allowAlias") is not True:
            raise ValueError("unimplemented heap domain")
        body = f"""
        List<int[]> values = new ArrayList<>();
        values.add(null); values.add(new int[0]);
        for (int length=1; length<=2; length++) for (int bits=0; bits<(1<<length); bits++) {{
            int[] a = new int[length];
            for(int i=0;i<length;i++) a[i]=(bits>>(length-i-1))&1;
            values.add(a);
        }}
        for (int l=0;l<values.size();l++) for (int r=0;r<=values.size();r++) {{
            boolean shared = r==values.size();
            if (shared && values.get(l)==null) continue;
            int[] left = duplicate(values.get(l));
            int[] right = shared ? left : duplicate(values.get(r));
            String input = json(Arrays.asList(left,right,shared));
            int result = {call}(left,right);
            emit(input, result, left, right);
        }}"""
        columns = ["input","return","left root","right root"]
    elif family == "reference array copy" and params == ["[Ljava/lang/Object;","[Ljava/lang/String;"] and "exceptional post-state" in effects:
        if domain["maxLength"] != 3 or domain["cells"] != [None,"A",1]:
            raise ValueError("unimplemented reference array domain")
        body = f"""
        Object[] alphabet = {{null,"A",Integer.valueOf(1)}};
        int limit=1;
        for (int length=0; length<=3; length++,limit*=3) for (int code=0;code<limit;code++) {{
            Object[] source=new Object[length];
            String[] destination=new String[length]; Arrays.fill(destination,"x");
            int n=code;
            for(int i=0;i<length;i++,n/=3) source[i]=alphabet[n%3];
            String exit="normal";
            try {{ {call}(source,destination); }} catch (ArrayStoreException e) {{ exit=e.getClass().getName(); }}
            emit(Arrays.asList(source),exit,destination);
        }}"""
        columns = ["input","exit","destination"]
    elif family == "bounded receiver history" and params == ["I"] and "reuse after a call" in effects:
        size, get = "size", "at"
        if not all(IDENT.fullmatch(x) for x in (size,get)) or domain["commands"] != [0,1,2] or domain["depth"] != 3:
            raise ValueError("unimplemented bounded receiver history")
        body = f"""
        int limit=1;
        for(int depth=0;depth<=3;depth++,limit*=3) for(int code=0;code<limit;code++) {{
            {owner} receiver=new {owner}();
            List<Integer> input=new ArrayList<>(), events=new ArrayList<>(), state=new ArrayList<>();
            int n=code;
            for(int i=0;i<depth;i++,n/=3) {{
                input.add(n%3); events.add(receiver.{name}(n%3));
            }}
            for(int i=0;i<receiver.{size}();i++) state.add(receiver.{get}(i));
            emit(input,state,events);
        }}"""
        columns = ["input","terminal state","acknowledgements"]
    elif family == "resource masks" and params == ["I"] and "ordered effects" in effects:
        result = descriptor.split(")")[1][1:-1].replace("/", ".")
        fields = [outcome_fields(v, runtime_jar.internal(result)) for v in views.values()]
        if fields[0] != fields[1]:
            raise ValueError("the two outcome projections need a correspondence")
        trace, primary = fields[0]
        if not all(IDENT.fullmatch(x) for x in (result,trace,primary)):
            raise ValueError("unspellable public outcome")
        body = f"""
        for(int input=0;input<{int(domain['masks'])};input++) {{
            {result} result={call}(input);
            Throwable thrown=result.{primary};
            List<String> suppressed=new ArrayList<>();
            if(thrown!=null) for(Throwable t:thrown.getSuppressed()) suppressed.add(t.getMessage());
            emit(input,thrown==null?null:thrown.getClass().getName(),result.{trace},suppressed);
        }}"""
        columns = ["input","exception class","close order","suppressed order"]
    elif family == "bounded delay" and params == ["I","J","J"] and "boundary invariant" in effects:
        body = f"""
        for(int attempt: new int[]{{0,1,30,31,32,62,63,64}}) {{
            long base=1, cap=Long.MAX_VALUE;
            long value={call}(attempt,base,cap);
            emit(attempt,value,(value>=base && value<=cap));
        }}"""
        columns = ["input","return","within declared bounds"]
    elif family in ("indexed collection", "seekable output", "throwing map update", "polygon bounds"):
        if not effects.intersection({"argument post-state","exceptional post-state","reuse after a call","public linkage","boundary invariant"}):
            raise ValueError("no changed state or operation on the requested public path")
        families = {
            "indexed collection": ("indexedCollection(owner,target)", ["input","rejection","key lookup","caller-owned view","rebuild"]),
            "seekable output": ("seekableStream(owner,target)", ["input","bytes","cursor","bytes after following write"]),
            "throwing map update": ("throwingUpdate(owner,target)", ["input","failure","size","iteration","contains key","retry","colliding key"]),
            "polygon bounds": ("polygonBounds(target)", ["input","return","vertices","bounds","vertex bounds","bounds agree"]),
        }
        operation, columns = families[family]
        body = f"""
        Class<?> owner = {owner}.class;
        java.lang.invoke.MethodType type = java.lang.invoke.MethodType.fromMethodDescriptorString({json.dumps(descriptor)},owner.getClassLoader());
        java.lang.reflect.Method target=owner.getMethod({json.dumps(name)},type.parameterArray());
        if(target.getReturnType()!=type.returnType()) throw new IllegalArgumentException("wrong public descriptor");
        PreservationHistories.{operation};
        """
    else:
        raise ValueError("no implemented caller for the nominated operation and admitted input shape")
    source = """import java.util.*;
import java.lang.reflect.Array;
public final class PreservationProbe {
    static int[] duplicate(int[] a) { return a == null ? null : a.clone(); }
    static String json(Object o) {
        if(o==null) return "null";
        if(o instanceof Number || o instanceof Boolean) return o.toString();
        if(o instanceof String) return "\\\"" + ((String)o).replace("\\\\","\\\\\\\\").replace("\\\"","\\\\\\\"") + "\\\"";
        List<String> items=new ArrayList<>();
        if(o instanceof Iterable<?>) for(Object item:(Iterable<?>)o) items.add(json(item));
        else if(o.getClass().isArray()) for(int i=0;i<Array.getLength(o);i++) items.add(json(Array.get(o,i)));
        else throw new IllegalArgumentException(o.getClass().getName());
        return "["+String.join(",",items)+"]";
    }
    static void emit(Object... fields) { System.out.println(json(Arrays.asList(fields))); }
    public static void main(String[] args) throws Exception {
""" + """
        Class<?> bound = """ + owner + """.class;
        emit("provider",bound.getProtectionDomain().getCodeSource().getLocation().toURI().getPath());
""" + body + "\n    }\n}\n"
    return {"source": source, "columns": columns, "domain": params_text, "effects": sorted(effects)}
