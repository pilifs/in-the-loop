"""Produce and independently decode two benign Apache Avro messages on the prepared JDK."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True, parents=True)
jdk = Path("/home/filip/.sdkman/candidates/java/21.0.13.0+9-tem")
mvn = Path("/home/filip/.sdkman/candidates/maven/3.10.0/bin/mvn")
with tempfile.TemporaryDirectory() as scratch:
    work = Path(scratch)
    shutil.copyfile(source / "pom.xml", work / "pom.xml")
    env = {**os.environ, "JAVA_HOME": str(jdk)}
    cp = work / "cp"
    subprocess.run([mvn, "-B", "-ntp", "org.apache.maven.plugins:maven-dependency-plugin:3.11.0:build-classpath",
                    "-Dmdep.outputFile=" + str(cp)], cwd=work, env=env, check=True)
    jars = [Path(j) for j in cp.read_text().strip().split(os.pathsep)]
    avro, = [p for p in jars if p.name == "avro-1.12.2.jar"]
    subprocess.run([jdk / "bin/javac", "-cp", cp.read_text().strip(), "-d", work, source / "Produce.java"], check=True)
    result = subprocess.check_output([jdk / "bin/java", "-cp", str(work) + os.pathsep + cp.read_text().strip(),
                                      "Produce", str(work)], text=True).strip()
    data = {p.name:base64.b64encode(p.read_bytes()).decode() for p in sorted(work.iterdir()) if p.suffix in (".avro", ".avsc")}
    expected = ["record-7.avro", "record-42.avro", "concatenated.avro", "unframed.avro", "writer.avsc", "reader.avsc"]
    if set(data) != set(expected) or len(result) != 16:
        raise ValueError("incomplete Avro producer evidence")
    record = {"schema":"guided-apache-avro-producer/v1", "version":"1.12.2",
              "producer":"org.apache.avro.message.BinaryMessageEncoder", "jarSha256":hashlib.sha256(avro.read_bytes()).hexdigest(),
              "writerFingerprint":result, "readerField":"reading", "decoded":[7,42], "unframed":-98, "bytes":data}
    (out / "producer.json").write_text(json.dumps(record, indent=2) + "\n")
