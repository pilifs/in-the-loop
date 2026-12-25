"""Print the job manifest that measures the registered questions, one job a case: python3 manifest.py LABEL CREATED [CASE ...]

The labels that start with `unmodified` ask the checker as it was before this brief, for the strict answers alone.
"""
import json
import sys

from registry import CASES, ROOT

HERE = "verification/experiments/proof-03-stateful-io"
NAMES = {"I1": "BoundedReader", "I2": "character filter", "I3": "Jimfs empty read", "I4": "CPIO checksum",
         "I5": "InspectedContent size", "I6": "multipart readers", "I7": "Avro big-decimal view",
         "T1": "text reader skip", "T2": "hidden mark after a reset", "T3": "read counts told", "T4": "repeated byte", "T5": "overwriting output",
         "T6": "CSV byte positions",
         "L1": "Commons IO against the law of java.io", "L2": "fastutil against the law", "L3": "Avro against the law", "L4": "Spring against the law",
         "U1": "Guava, unseen", "U2": "Jackson, Jetty, Woodstox, Groovy, Spring and Netty, unseen", "U3": "Commons Lang and a Commons IO channel, unseen",
         "U4": "HttpCore and a Commons Compress channel, unseen", "U5": "fastutil slabs, unseen", "U6": "Commons IO sequence reader, unseen",
         "B1": "buffers of any size in the JDK and Commons IO", "B2": "fastutil's buffer of any size", "B3": "protobuf's decoder and Woodstox's reader",
         "B4": "Avro's decoder and its stream", "B5": "ANTLR's character stream"}


def key(prefix):
    path, = (ROOT / "verification/readiness/receipts").glob(prefix + "*.json")
    return {"readiness": path.stem}


# A claim that stays open uses its whole time, and the slices of I4 take minutes. Every claim gets at least this many seconds,
# so that a busy machine decides none of them.
SECONDS = 240
# The size after a million bytes (T4.2) is proved in the second attempt at it, which gets three quarters of the time.
PATIENT = {"T4": 600}
LONGER = {"I1": "9m", "I2": "6m", "I4": "10m", "L1": "20m", "L2": "8m", "L3": "15m", "L4": "8m", "T4": "10m", "U1": "20m", "U2": "30m", "U4": "10m", "U6": "10m",
          "B1": "25m", "B2": "8m", "B3": "20m", "B4": "20m", "B5": "10m"}
# The measured peaks are 0.2 to 1.7 GiB. The settled and held-back batches still asked for 10 and waited for the room.
MEMORY = "10G" if sys.argv[1] in ("settled", "held-back") else "3G"

# The build of lib/ at 0dad3736c209 that the baseline batch used, by the digest its results name. The runner builds a checker from
# the job's own commit, so this one is an input: the operation names the runner's build of that tree of lib/ and its digest.
UNMODIFIED = "c5e45794be4fcb3867b605af4b39ae986e6639c02bde18fe859d89d9ee3303f8"
# What a case's own setup leaves out. The earlier setup of T5 names JDK 17, and its questions are asked on 21. This operation is
# another case's, and nothing but the JDK is read from it.
BESIDE = {"T5": ["2bf8e5b101a7"], "L2": ["2bf8e5b101a7"], "U5": ["2bf8e5b101a7"], "B2": ["2bf8e5b101a7"]}


def unmodified():
    build, = json.loads((ROOT / f"verification/readiness/{UNMODIFIED}.json").read_text())["reads"]
    return f" --checker {build['path']} --held {build['sha256']} --no-jvm"


label, created, *cases = sys.argv[1:]
old, one = label.startswith("unmodified"), label.endswith("laws")
rows = [dict(row=name, vars=dict(what=NAMES[name], seconds=str(SECONDS if old else PATIENT.get(name, SECONDS))),
             override=dict(needs=[key(CASES[name][k]) for k in ("readiness", "held") if k in CASES[name]] + [key(k) for k in BESIDE.get(name, [])]
                           + [{"readiness": UNMODIFIED}] * old,
                           resources=dict(cpus=4, memory=MEMORY, duration="2m" if old else LONGER.get(name, "4m"), timeout="45m", disk="2G")))
        for name in (cases or CASES)]
print(json.dumps(dict(
    schema="itl-job-batch/v1", batch=f"proof-03-{label}", created=created, title=f"Stateful I/O questions, {label}",
    template=dict(
        title=f"{{row}} · {{what}}: registered questions on {'one side' if one else 'both sides'}, {label}",
        description=f"Ask a fresh JVM every registered point of each question on {'the landing' if one else 'the parent and the landing'}, then ask the strict native checker for the "
                    "same statement. A refutation counts only when the JVM repeats its input. A stopped claim keeps the first operation it stopped at. "
                    "The job passes when every question was asked: a contradicted prediction is a result, not a failure.",
        purpose="verify", workload="verification", case="proof-03-stateful-io",
        labels=dict(capability=["jvmcontract:prove", "public:jvm"]), requires=["java", "javac"] + ["jvmcontract"] * (not old),
        resources=dict(cpus=4, memory="6G", duration="4m", timeout="25m", disk="2G"), environment=dict(network="none"),
        steps=[dict(name="Every JVM point, then the strict claims and replays", phase="proof",
                    run=f"python3 {HERE}/measure.py {label} --case {{row}} --workers 4 --seconds {{seconds}}{unmodified() if old else ''}")],
        outputs=[f"{HERE}/runs/{label}/{{row}}"]),
    rows=rows), indent=1))
