"""Small, isolated Java observations. Only the queue driver invokes a checker."""
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

CASES = {"price": 5, "setter": 5, "bad": -1, "inverse": 0, "init": 0, "jdk": -1}
LIMITS = ["-Xmx192m", "-XX:ActiveProcessorCount=1", "-XX:ReservedCodeCacheSize=64m"]
COMPILE = ["javac", *["-J" + flag for flag in LIMITS], "-g", "-parameters", "-proc:none",
           "--release", "17", "-encoding", "UTF-8"]


def source(case, side):
    """A separate compilation unit for every binary name. 'same' duplicates the old build."""
    new, control = side == "after", side == "control"
    files = {}
    if case == "price":
        files["Price"] = "public interface Price { int cents(); }"
        value = "c + 1" if new else "c"
        files["Net"] = f"""public final class Net implements Price {{
    public final int c;
    public Net(int c) {{ this.c = c; }}
    public int cents() {{ return {value}; }}
}}"""
        method = "public static Price price(int c) { return new Net(c); }"
    elif case == "setter":
        files["Account"] = """public class Account {
    public int level;
    public boolean locked;
    public void setLevel(int v) { level = v; locked = false; }
}"""
        method = """public static boolean m(int v) {
        Account a = new Account();
        a.locked = true;
        a.setLevel(v);
        return a.locked;
    }"""
    elif case in ("bad", "jdk"):
        exception = "Bad" if case == "bad" else "IllegalArgumentException"
        if case == "bad":
            files["Bad"] = "public class Bad extends RuntimeException { public Bad() { super(); } }"
        files["H"] = f"""public class H {{
    public static int square(int x) {{
        if (x < 0) throw new {exception}();
        return x * x;
    }}
}}"""
        body = "return H.square(x);"
        if not new:
            offset = " + 1" if control else ""
            body = f"try {{ return H.square(x){offset}; }} catch ({exception} e) {{ return 0; }}"
        method = "public static int m(int x) { " + body + " }"
    elif case == "inverse":
        files["H"] = "public class H { public static double inverse(double x) { return 1.0 / x; } }"
        expression = "H.inverse(0.0 - n) > 0" if new else "H.inverse(-(double)n) > 0"
        if control:
            expression = "!(" + expression + ")"
        method = "public static boolean m(int n) { return " + expression + "; }"
    elif case == "init":
        files["H"] = """public class H {
    static { M.k = %d; }
    public static int square(int x) { return x * x; }
}""" % (2 if new else 1)
        offset = " + 1" if control else ""
        method = "public static int k;\n    public static int m(int x) { return H.square(x) + k" + offset + "; }"
    else:
        raise ValueError(case)
    files["M"] = "public class M {\n    " + method + "\n}"
    return {name: "package obs;\n" + text + "\n" for name, text in files.items()}


def observer(case):
    # Keep the driver off the checker class path. Only the expected exception is an observation.
    value = "M.price(x).cents()" if case == "price" else "M.m(x)"
    body = 'System.out.println("returns " + ' + value + ');'
    if case in ("bad", "jdk"):
        exception = "Bad" if case == "bad" else "IllegalArgumentException"
        body = ('try { ' + body + ' } catch (' + exception + ' e) { '
                'System.out.println("throws " + e.getClass().getName()); }')
    if case == "setter":
        body += """
        Account fresh = new Account();
        boolean old = fresh.locked;
        fresh.setLevel(x);
        System.out.println("fresh " + old + " " + fresh.level + " " + fresh.locked);
        Account changed = new Account();
        changed.locked = true;
        changed.setLevel(x);
        System.out.println("caller true " + changed.level + " " + changed.locked);"""
    return """package obs;
public class Witness {
    public static void main(String[] args) {
        int x = Integer.parseInt(args[0]);
        %s
    }
}
""" % body


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def run(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=20, text=True).stdout.strip()


def tools(*names):
    result = {}
    for name in names:
        path = Path(shutil.which(name)).resolve()
        p = subprocess.run([name, "--version"], text=True, capture_output=True, check=True, timeout=10)
        result[name] = dict(sha256=digest(path), version=(p.stdout + p.stderr).strip())
    return result


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text, encoding="utf-8")


def jvm(case, *, controls=True, program=source, driver=observer, witnesses=None, package="obs"):
    record = dict(case=case, tools=tools("java", "javac"), builds={}, observations={})
    inputs = [CASES[case]]
    if case in ("bad", "jdk"):
        inputs.append(2)
    if witnesses is not None:
        inputs = witnesses
    sides = ["before"]
    if case != "setter":
        sides.append("after")
        if controls:
            sides.append("same")
            if case in ("bad", "inverse", "init"):
                sides.append("control")
    for side in sides:
        src, out = Path("src", side, package), Path("classes", side)
        for name, text in program(case, side).items():
            write(src / (name + ".java"), text)
        out.mkdir(parents=True)
        args = [*COMPILE, "-classpath", str(out), "-d", str(out), *map(str, sorted(src.glob("*.java")))]
        run(args)
        classes = sorted(out.rglob("*.class"))
        record["builds"][side] = dict(command=args, classes={p.name: digest(p) for p in classes},
                                      sources={p.name: digest(p) for p in sorted(src.glob("*.java"))})
        disassembled = run(["javap", "-J-Xmx192m", "-v", "-p", "-c", "-classpath", str(out),
                            *[package + "." + p.stem for p in classes]])
        write(Path("disassembly", side + ".txt"), disassembled.replace(str(Path.cwd()), ".") + "\n")
    if "same" in sides and record["builds"]["same"]["classes"] != record["builds"]["before"]["classes"]:
        raise ValueError("unchanged builds disagree")
    write(Path("driver/Witness.java"), driver(case))
    run([*COMPILE, "-classpath", "classes/before", "-d", "driver", "driver/Witness.java"])
    for side in sides:
        observations = {}
        for x in inputs:
            args = ["java", *LIMITS]
            if case == "init":
                args.append(f"-Xlog:class+init=info:file=init-{side}.log")
            args += ["-classpath", "driver" + os.pathsep + "classes/" + side, package + ".Witness", str(x)]
            observations[str(x)] = dict(command=args, output=run(args))
        record["observations"][side] = observations
    if case == "setter":
        for name, fields in (("level", "this.level"), ("both", "this.level, this.locked")):
            write(Path(name + ".contract"), f"{package}.Account#setLevel\n  writes: {fields}\n  assert: this.level == v\n")
    record["inputs"] = {str(f): digest(f) for f in sorted(Path(".").rglob("*"))
                        if f.is_file() and f.suffix in (".class", ".contract", ".java")}
    write(Path("jvm.json"), json.dumps(record, indent=2) + "\n")
    return record


if __name__ == "__main__":
    case, root = sys.argv[1:]
    Path(root).mkdir(parents=True)
    os.chdir(root)
    print(json.dumps(jvm(case)["observations"], sort_keys=True))
