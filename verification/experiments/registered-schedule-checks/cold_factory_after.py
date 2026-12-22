"""Priority 5b evaluation: cold factory lookup and static field reads on lz4-java 1.7.1 and 1.8.0."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FOLLOW_UPS = ROOT / "verification/experiments/proof-follow-ups"
sys.path.insert(0, str(FOLLOW_UPS))
sys.path.insert(0, str(ROOT / "lib/python"))
import inputs
import jvmcontract_io as wire

EXPECTED_CALLER = {
    "streams/Partitions.class": "c0492871824ce1219467da92b85a119e2c5763109f34920a87a147b913109677",
    "streams/Scalar32.class": "9c774b5024d723111b4ed4eb04dda36e249a82ad4ad378cd0cf70b1e1e636f1a",
}
JAVA_SAFE_CLASSES = [
    "net.jpountz.xxhash.XXHash32JavaSafe",
    "net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory",
    "net.jpountz.xxhash.XXHash64JavaSafe",
    "net.jpountz.xxhash.StreamingXXHash64JavaSafe$Factory",
]
RELEASES = {
    "lz4-1.7.1": {"release": "1.7.1", "oldStop": "net.jpountz.xxhash.XXHashFactory.classInstance:164"},
    "lz4-1.8.0": {"release": "1.8.0", "oldStop": "net.jpountz.xxhash.XXHashFactory.classInstance:166"},
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prove(binary, work, home, classes, classpath_entries, target, label, assume=None, post="result",
          unwind=64, max_array=64, timeout=120, cache_dir=None):
    run_dir = work / label
    run_dir.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        JAVA_HOME=str(home),
        PATH=str(home / "bin") + os.pathsep + os.environ["PATH"],
    )
    cp_str = os.pathsep.join(str(p) for p in classpath_entries)
    argv = [
        str(binary),
        "prove",
        target,
        "--classes",
        str(classes),
        "--classpath",
        cp_str,
        "--assert",
        post,
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        str(unwind),
        "--max-array-length",
        str(max_array),
        "--timeout",
        str(timeout),
        "--work",
        str(run_dir / "work"),
        "--report",
        str(run_dir / "report"),
        "--json",
    ]
    if assume is not None:
        argv.extend(["--assume", assume])
    if cache_dir is not None:
        argv.extend(["--cache", str(cache_dir)])
    before_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.monotonic()
    proc = subprocess.run(argv, cwd=run_dir, env=env, capture_output=True, text=True, timeout=timeout + 30)
    wall = round(time.monotonic() - t0, 4)
    after_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = round(
        (after_children.ru_utime - before_children.ru_utime)
        + (after_children.ru_stime - before_children.ru_stime),
        4,
    )
    decoded, completion = wire.read(proc.stdout, "prove", proc.returncode, rows=1)
    if not completion.ok:
        raise ValueError(f"{label}: {completion.reason}")
    row, = decoded.outcomes
    facts = wire.facts(row)
    if row["target"] != target or facts["assumedGaps"] or facts["contractGaps"]:
        raise ValueError(f"{label}: different target or relaxed gaps")
    if facts["verdict"] == "verified" and not (
        facts["complete"] and facts["proof"] and facts["vacuity"] == "non-vacuous"
    ):
        raise ValueError(f"{label}: incomplete or vacuous proof")
    if facts["verdict"] == "violation" and not (facts["reproduced"] and facts["replayedBy"] == "jvm"):
        raise ValueError(f"{label}: missing JVM replay")
    return {
        "exit": proc.returncode,
        "wallSeconds": wall,
        "cpuSeconds": cpu,
        "searchSeconds": (row.get("search") or {}).get("seconds"),
        "verdict": row["verdict"],
        "reuse": row.get("reuse"),
        "facts": facts,
        "counterexample": row.get("counterexample"),
        "problem": row.get("problem") or "",
        "outcomeSha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
    }


PROBE_JAVA = r"""package net.jpountz.xxhash;

import java.lang.reflect.Field;
import java.net.URL;

public final class ColdFactoryProbe {
    static final class FailingInit {
        public static final Object INSTANCE = fail();
        private static Object fail() {
            throw new IllegalStateException("cold-init-failure");
        }
    }

    private static <T> T classInstance(String name) throws ReflectiveOperationException {
        ClassLoader loader = XXHashFactory.class.getClassLoader();
        loader = loader == null ? ClassLoader.getSystemClassLoader() : loader;
        Class<?> c = loader.loadClass(name);
        Field f = c.getField("INSTANCE");
        @SuppressWarnings("unchecked")
        T value = (T) f.get(null);
        return value;
    }

    public static boolean lookupAndReadAllFourJavaSafe() throws ReflectiveOperationException {
        XXHash32 h32 = classInstance("net.jpountz.xxhash.XXHash32JavaSafe");
        StreamingXXHash32.Factory s32 = classInstance("net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory");
        XXHash64 h64 = classInstance("net.jpountz.xxhash.XXHash64JavaSafe");
        StreamingXXHash64.Factory s64 = classInstance("net.jpountz.xxhash.StreamingXXHash64JavaSafe$Factory");

        if (h32 == null || s32 == null || h64 == null || s64 == null) return false;
        if (h32 != classInstance("net.jpountz.xxhash.XXHash32JavaSafe")) return false;
        if (s32 != classInstance("net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory")) return false;
        if (h64 != classInstance("net.jpountz.xxhash.XXHash64JavaSafe")) return false;
        if (s64 != classInstance("net.jpountz.xxhash.StreamingXXHash64JavaSafe$Factory")) return false;
        if (h32.getClass() != XXHash32JavaSafe.class) return false;
        if (h64.getClass() != XXHash64JavaSafe.class) return false;

        byte[] sample = new byte[]{0x00, 0x01, 0x02, 0x03, 0x04};
        int d32 = h32.hash(sample, 0, sample.length, 0);
        StreamingXXHash32 st32 = s32.newStreamingHash(0);
        st32.update(sample, 0, sample.length);
        if (d32 != st32.getValue()) return false;

        long d64 = h64.hash(sample, 0, sample.length, 0L);
        StreamingXXHash64 st64 = s64.newStreamingHash(0L);
        st64.update(sample, 0, sample.length);
        return d64 == st64.getValue();
    }

    public static boolean absentFieldAndClassControls() throws ReflectiveOperationException {
        ClassLoader loader = XXHashFactory.class.getClassLoader();
        Class<?> c = loader.loadClass("net.jpountz.xxhash.XXHash32JavaSafe");
        try {
            c.getField("MISSING_INSTANCE");
            return false;
        } catch (NoSuchFieldException expected) {
            // expected
        }
        try {
            loader.loadClass("net.jpountz.xxhash.MissingJavaSafe");
            return false;
        } catch (ClassNotFoundException expected) {
            return true;
        }
    }

    public static boolean failingInitializerControl() throws ReflectiveOperationException {
        Class<?> c = XXHashFactory.class.getClassLoader().loadClass("net.jpountz.xxhash.ColdFactoryProbe$FailingInit");
        Field f = c.getField("INSTANCE");
        try {
            f.get(null);
            return false;
        } catch (ExceptionInInitializerError first) {
            if (!(first.getCause() instanceof IllegalStateException)) return false;
        }
        try {
            f.get(null);
            return false;
        } catch (NoClassDefFoundError second) {
            return true;
        }
    }

    public static boolean reversedSelfCheckControl() throws ReflectiveOperationException {
        XXHash32 h32 = classInstance("net.jpountz.xxhash.XXHash32JavaSafe");
        StreamingXXHash32.Factory s32 = classInstance("net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory");
        byte[] sample = new byte[]{11, 22, 33, 44};
        int oneShot = h32.hash(sample, 0, sample.length, 0);
        StreamingXXHash32 stream = s32.newStreamingHash(0);
        stream.update(sample, 0, sample.length);
        if (oneShot == stream.getValue()) {
            throw new AssertionError();
        }
        return true;
    }

    public static boolean platformLoaderControl() throws ReflectiveOperationException {
        return ClassLoader.getPlatformClassLoader().loadClass("net.jpountz.xxhash.XXHash32JavaSafe") != null;
    }

    public static boolean wrongLoaderControl(ClassLoader foreign) throws ReflectiveOperationException {
        return foreign.loadClass("net.jpountz.xxhash.XXHash32JavaSafe") != null;
    }

    public static boolean releaseProviderSelected() throws ReflectiveOperationException {
        XXHash32 h32 = classInstance("net.jpountz.xxhash.XXHash32JavaSafe");
        byte[] empty = new byte[0];
        return h32.hash(empty, 0, 0, 0) == 0x02cc5d05;
    }

    public static void main(String[] args) throws Exception {
        if (!lookupAndReadAllFourJavaSafe() || !absentFieldAndClassControls() || !failingInitializerControl()) {
            throw new AssertionError("ColdFactoryProbe positive control failed");
        }
        try {
            ClassLoader.getPlatformClassLoader().loadClass("net.jpountz.xxhash.XXHash32JavaSafe");
            throw new AssertionError("platform loader unexpectedly resolved XXHash32JavaSafe");
        } catch (ClassNotFoundException expected) {
            // expected: platform loader does not load application classpath providers
        }
        String[] names = new String[]{
            "net.jpountz.xxhash.XXHash32JavaSafe",
            "net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory",
            "net.jpountz.xxhash.XXHash64JavaSafe",
            "net.jpountz.xxhash.StreamingXXHash64JavaSafe$Factory",
        };
        ClassLoader appLoader = XXHashFactory.class.getClassLoader();
        for (String name : names) {
            Class<?> cls = appLoader.loadClass(name);
            Object inst = cls.getField("INSTANCE").get(null);
            URL loc = cls.getProtectionDomain().getCodeSource().getLocation();
            String loaderTag = cls.getClassLoader() == appLoader ? "application" : String.valueOf(cls.getClassLoader());
            System.out.println(name + "\t" + inst.getClass().getName() + "\t" + loc + "\t" + loaderTag);
        }
    }
}
"""

CROSS_PACKAGE_JAVA = r"""package otherpkg;

import java.lang.reflect.Field;
import net.jpountz.xxhash.XXHashFactory;

public final class CrossPackageProbe {
    public static boolean inaccessiblePackagePrivateTargetThrows() throws ReflectiveOperationException {
        Class<?> c = XXHashFactory.class.getClassLoader().loadClass("net.jpountz.xxhash.XXHash32JavaSafe");
        Field f = c.getField("INSTANCE");
        try {
            f.get(null);
            return false;
        } catch (IllegalAccessException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        if (!inaccessiblePackagePrivateTargetThrows()) {
            throw new AssertionError("CrossPackageProbe failed");
        }
    }
}
"""

SHADOW_JAVA = r"""package net.jpountz.xxhash;

import java.nio.ByteBuffer;

final class XXHash32JavaSafe extends XXHash32 {
    public static final XXHash32 INSTANCE = new XXHash32JavaSafe();

    @Override
    public int hash(byte[] buf, int off, int len, int seed) {
        return 0x11223344;
    }

    @Override
    public int hash(ByteBuffer buf, int off, int len, int seed) {
        return 0x11223344;
    }
}
"""


def build_shadow_jar(home, work, release_jar):
    shadow_dir = work / "shadow-classes"
    shadow_dir.mkdir(parents=True, exist_ok=True)
    shadow_src = work / "ShadowXXHash32JavaSafe.java"
    shadow_src.write_text(SHADOW_JAVA)
    subprocess.run(
        [home / "bin/javac", "-J-XX:-UsePerfData", "--release", "8", "-g", "-proc:none",
         "-cp", str(release_jar), "-d", str(shadow_dir), str(shadow_src)],
        check=True,
        timeout=30,
    )
    shadow_jar = work / "shadow-xxhash32.jar"
    with zipfile.ZipFile(shadow_jar, "w", zipfile.ZIP_DEFLATED) as zf:
        cls_file = shadow_dir / "net/jpountz/xxhash/XXHash32JavaSafe.class"
        entry = zipfile.ZipInfo("net/jpountz/xxhash/XXHash32JavaSafe.class", (1980, 1, 1, 0, 0, 0))
        zf.writestr(entry, cls_file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    return shadow_jar, hashlib.sha256(cls_file.read_bytes()).hexdigest()


def main():
    try:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    except OSError:
        pass
    home = inputs.jdk()
    binary = Path(os.environ["JVMCONTRACT"])
    caller_sources = sorted((ROOT / "examples/653-lz4-warm-streaming-xxh32/adapter/streams").glob("*.java"))
    receipt = {
        "schema": "cold-factory-after/v1",
        "job": os.environ["VERIFY_JOB_ID"],
        "libTree": os.environ["JVMCONTRACT_LIB_TREE"],
        "readiness": os.environ["ITL_READINESS_KEY"],
        "pinnedCpus": len(os.sched_getaffinity(0)),
        "checkerSha256": digest(binary),
        "releases": {},
    }
    cache = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    with tempfile.TemporaryDirectory(prefix="cold-factory-after-", dir=cache) as tmp:
        work = Path(tmp)
        for key, spec in RELEASES.items():
            jar = inputs.original(key)
            rel_work = work / key
            rel_work.mkdir()

            # 1. Compile original streams.Partitions caller and check exact class digests.
            caller_dir = rel_work / "caller"
            compiled = inputs.compile_at(home, caller_dir, [jar], *caller_sources)
            if compiled != EXPECTED_CALLER:
                raise ValueError(f"unexpected compiled caller digests on {key}: {compiled}")

            # 2. Compile focused ColdFactoryProbe in package net.jpountz.xxhash and bind all 4 JavaSafe classes on JVM.
            probe_src = rel_work / "ColdFactoryProbe.java"
            probe_src.write_text(PROBE_JAVA)
            cross_src = rel_work / "CrossPackageProbe.java"
            cross_src.write_text(CROSS_PACKAGE_JAVA)
            probe_dir = rel_work / "probe"
            probe_dir.mkdir()
            subprocess.run(
                [home / "bin/javac", "-J-XX:-UsePerfData", "-parameters", "-g", "-proc:none",
                 "-cp", str(jar), "-d", str(probe_dir), str(probe_src), str(cross_src)],
                check=True,
                timeout=30,
            )
            inputs.java(home, [probe_dir, jar], "otherpkg.CrossPackageProbe")
            jvm_lines = inputs.java(home, [probe_dir, jar], "net.jpountz.xxhash.ColdFactoryProbe")
            if len(jvm_lines) != 4:
                raise ValueError(f"expected 4 JavaSafe binding lines on {key}, got {jvm_lines}")
            class_bindings = {}
            with zipfile.ZipFile(jar) as zf:
                for line, expected_name in zip(jvm_lines, JAVA_SAFE_CLASSES):
                    cls_name, inst_cls, location, loader_tag = line.split("\t")
                    if (
                        cls_name != expected_name
                        or inst_cls != expected_name
                        or location != "file:" + str(jar)
                        or loader_tag != "application"
                    ):
                        raise ValueError(f"unexpected JVM class binding on {key}: {line}")
                    internal = cls_name.replace(".", "/") + ".class"
                    class_bindings[cls_name] = {
                        "instanceClass": inst_cls,
                        "codeSource": location,
                        "loader": loader_tag,
                        "classSha256": hashlib.sha256(zf.read(internal)).hexdigest(),
                    }

            # 3. Focused cold lookup + static read proof and controls.
            focused = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#lookupAndReadAllFourJavaSafe",
                "focused-four-javasafe",
            )
            if focused["verdict"] != "verified":
                raise ValueError(f"focused cold lookup proof failed on {key}: {focused}")

            absent = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#absentFieldAndClassControls",
                "control-absent",
            )
            failing_init = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#failingInitializerControl",
                "control-failing-init",
            )
            reversed_self = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#reversedSelfCheckControl",
                "control-reversed-self-check",
            )
            platform_loader = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#platformLoaderControl",
                "control-platform-loader",
            )
            wrong_loader = prove(
                binary, rel_work, home, probe_dir, [jar],
                "net.jpountz.xxhash.ColdFactoryProbe#wrongLoaderControl",
                "control-wrong-loader",
            )
            cross_pkg = prove(
                binary, rel_work, home, probe_dir, [jar],
                "otherpkg.CrossPackageProbe#inaccessiblePackagePrivateTargetThrows",
                "control-cross-package",
            )
            if (
                absent["verdict"] != "verified"
                or failing_init["verdict"] != "verified"
                or cross_pkg["verdict"] != "verified"
                or reversed_self["verdict"] != "violation"
                or "AssertionError" not in (reversed_self.get("counterexample") or {}).get("outcome", "")
                or platform_loader["verdict"] != "unverifiable"
                or "getPlatformClassLoader" not in platform_loader["problem"]
                or wrong_loader["verdict"] != "unverifiable"
                or "java.lang.ClassLoader" not in wrong_loader["problem"]
            ):
                raise ValueError(
                    f"cold lookup control mismatch on {key}: absent={absent['verdict']}, init={failing_init['verdict']}, "
                    f"cross={cross_pkg['verdict']}, reversed={reversed_self['verdict']}, "
                    f"platform={platform_loader}, loader={wrong_loader}"
                )

            # 4. Shadowing JAR provider-order and proof-cache reuse invalidation control.
            shadow_jar, shadow_cls_sha = build_shadow_jar(home, rel_work, jar)
            cache_dir = rel_work / "proof-cache"
            release_first_1 = prove(
                binary, rel_work, home, probe_dir, [jar, shadow_jar],
                "net.jpountz.xxhash.ColdFactoryProbe#releaseProviderSelected",
                "provider-release-first-1", cache_dir=cache_dir,
            )
            release_first_2 = prove(
                binary, rel_work, home, probe_dir, [jar, shadow_jar],
                "net.jpountz.xxhash.ColdFactoryProbe#releaseProviderSelected",
                "provider-release-first-2", cache_dir=cache_dir,
            )
            shadow_first = prove(
                binary, rel_work, home, probe_dir, [shadow_jar, jar],
                "net.jpountz.xxhash.ColdFactoryProbe#releaseProviderSelected",
                "provider-shadow-first", cache_dir=cache_dir,
            )
            if (
                release_first_1["verdict"] != "verified"
                or release_first_1["reuse"] is not None
                or release_first_2["verdict"] != "verified"
                or (release_first_2["reuse"] or {}).get("kind") != "exact"
                or shadow_first["verdict"] != "violation"
                or shadow_first["reuse"] is not None
            ):
                raise ValueError(
                    f"shadowing JAR / cache invalidation failed on {key}: "
                    f"r1={release_first_1}, r2={release_first_2}, shadow={shadow_first}"
                )

            # 5. Original entry streams.Partitions#history(int) with unchanged randomized 32/64-bit self-checks.
            original_entry = prove(
                binary, rel_work, home, caller_dir, [jar],
                "streams.Partitions#history(int)",
                "original-partitions-history",
                assume=inputs.REG["guard"],
                post=inputs.REG["assertion"],
                unwind=inputs.REG["bounds"]["unwind"],
                max_array=inputs.REG["bounds"]["maxArrayLength"],
                timeout=120,
            )
            prob = original_entry["problem"]
            if (
                original_entry["verdict"] != "unverifiable"
                or "ClassLoader.loadClass" in prob
                or "Class.getField" in prob
                or "Field.get(" in prob
                or "java.util.Random.<init>()V" not in prob
                or "net.jpountz.xxhash.XXHashFactory.<init>" not in prob
            ):
                raise ValueError(
                    f"original entry did not advance through lookup/read to Random.<init>()V on {key}: {original_entry}"
                )

            receipt["releases"][key] = {
                "release": spec["release"],
                "jarSha256": digest(jar),
                "caller": compiled,
                "previousStopSite": spec["oldStop"],
                "javaSafeBindings": class_bindings,
                "focusedLookupAndRead": focused,
                "controls": {
                    "absentFieldAndClass": absent,
                    "failingInitializer": failing_init,
                    "crossPackageInaccessible": cross_pkg,
                    "reversedSelfCheck": reversed_self,
                    "platformLoader": platform_loader,
                    "wrongLoaderParameter": wrong_loader,
                    "shadowingJarAndCacheInvalidation": {
                        "shadowClassSha256": shadow_cls_sha,
                        "releaseFirstCold": release_first_1,
                        "releaseFirstCached": release_first_2,
                        "shadowFirstInvalidated": shadow_first,
                    },
                },
                "originalEntry": original_entry,
            }
    out_path = HERE / "cold-factory-after.json"
    out_path.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
