"""Capture the consumer POM attached by each Maven CLI and resolve its installed coordinates with Maven 3."""
import base64
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile

OLDER = Path("/home/filip/.sdkman/candidates/maven/3.10.0")
MIRROR = Path("/home/filip/.cache/in-the-loop/git-mirrors/maven.git")
ASSEMBLY = "apache-maven/src/assembly/maven/"
PLUGIN = "calibration:calibration-maven-plugin:1:"


def pom(artifact, contents="", model="4.0.0"):
    return ('<project xmlns="http://maven.apache.org/POM/' + model + '"><modelVersion>' + model
            + '</modelVersion><groupId>calibration</groupId><artifactId>' + artifact
            + '</artifactId><version>1</version>' + contents + '</project>')


def dep(name):
    return '<dependency><groupId>calibration</groupId><artifactId>' + name + '</artifactId><version>1</version></dependency>'


def local(repo, name):
    path = repo / "calibration" / name / "1"
    path.mkdir(exist_ok=True,parents=True)
    (path / (name + "-1.pom")).write_text(pom(name))
    with zipfile.ZipFile(path / (name + "-1.jar"), "w") as jar:
        jar.writestr("marker",name)
    return path


def plugin(repo, source, work, jdk):
    name = "calibration-maven-plugin"
    path = local(repo,name)
    classes = work / "mojo-classes"
    classes.mkdir()
    subprocess.run([jdk/"bin/javac","-proc:none","--release","11","-cp",str(OLDER/"lib/*"),"-d",classes,source],check=True)
    goals = []
    for goal in ("capture","resolve"):
        goals.append("<mojo><goal>" + goal + "</goal><description>Read project output</description>"
                     + ("<requiresDependencyResolution>runtime</requiresDependencyResolution>" if goal == "resolve" else "")
                     + "<requiresProject>true</requiresProject><implementation>calibration.CalibrationMojo</implementation>"
                       "<language>java</language><instantiationStrategy>per-lookup</instantiationStrategy>"
                       "<executionStrategy>once-per-session</executionStrategy><parameters>"
                       "<parameter><name>project</name><type>org.apache.maven.project.MavenProject</type><required>true</required><editable>false</editable></parameter>"
                       "<parameter><name>observation</name><type>java.lang.String</type><required>true</required><editable>false</editable></parameter>"
                       "</parameters><configuration><project implementation=\"org.apache.maven.project.MavenProject\" default-value=\"${project}\"/>"
                       "<observation implementation=\"java.lang.String\" default-value=\"" + goal + "\"/></configuration></mojo>")
    descriptor = ("<plugin><name>Calibration artifact reader</name><description>Read Maven output</description>"
                  "<groupId>calibration</groupId><artifactId>" + name + "</artifactId><version>1</version>"
                  "<goalPrefix>calibration</goalPrefix><isolatedRealm>false</isolatedRealm>"
                  "<inheritedByDefault>true</inheritedByDefault><mojos>" + "".join(goals) + "</mojos><dependencies/></plugin>")
    with zipfile.ZipFile(path/(name+"-1.jar"),"w") as jar:
        jar.writestr("META-INF/maven/plugin.xml",descriptor)
        jar.write(classes/"calibration/CalibrationMojo.class","calibration/CalibrationMojo.class")


def distribution(work, rev, cp):
    home = work / "maven-original"
    for name in ("lib","boot","bin","conf/logging"):
        (home/name).mkdir(parents=True,exist_ok=True)
    members = subprocess.check_output(["git","--git-dir",MIRROR,"ls-tree","-r","--name-only",rev,"--",ASSEMBLY+"conf",ASSEMBLY+"bin/m2.conf"],text=True)
    for member in members.splitlines():
        dest = home/member.removeprefix(ASSEMBLY)
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(subprocess.check_output(["git","--git-dir",MIRROR,"show",rev+":"+member]))
    for path in cp:
        (home/("boot" if path.name.startswith("plexus-classworlds-") else "lib")/path.name).symlink_to(path)
    return home


def run(home, jdk, repo, work, goal, env):
    boot, = (home/"boot").glob("plexus-classworlds-*.jar")
    cmd = [jdk/"bin/java","-Xmx512m","--add-opens=java.base/java.lang=ALL-UNNAMED",
           "-Duser.home="+str(work.parent/"home"),"-Dmaven.home="+str(home),
           "-Dclassworlds.conf="+str(home/"bin/m2.conf"),"-Dmaven.multiModuleProjectDirectory="+str(work),
           "-cp",boot,"org.codehaus.plexus.classworlds.launcher.Launcher","-B","-o","-ntp",
           "-Dmaven.repo.local="+str(repo),PLUGIN+goal]
    if home != OLDER:
        cmd.insert(-1, "-Dmaven.consumer.pom.flatten=true")
    proc = subprocess.run(cmd,cwd=work,env=env,capture_output=True,text=True,timeout=100)
    lines = (proc.stdout+"\n"+proc.stderr).splitlines()
    return {"exit":proc.returncode,"messages":[line.strip()[:520] for line in lines if re.search(r'\[ERROR\]|Exception|Unrecognised tag|requires Maven',line)][:12]}


def parse_pom(data):
    root = ET.fromstring(data)
    for e in root.iter():
        e.tag = e.tag.split("}")[-1]
    def dependencies(node):
        return [d.text for d in node.findall("dependencies/dependency/artifactId")]
    return {"modelVersion":root.findtext("modelVersion"),"dependencies":dependencies(root),
            "profiles":[{"id":p.findtext("id"),"packaging":p.findtext("activation/packaging"),
                         "jdk":p.findtext("activation/jdk"),"dependencies":dependencies(p)} for p in root.findall("profiles/profile")]}


def observe(folder, work, spec, side, cp, jdk):
    repo, producer, consumer, control = [work/n for n in ("repository","producer","consumer","control")]
    for d in (producer,consumer,control,work/"home"): d.mkdir()
    # Maven 3 can request its default legacy plugin dependency. Supply the exact files
    # of the existing Maven setup bundle, while all calibration inputs stay private to this invocation.
    bundled = Path("/home/filip/.cache/in-the-loop/readiness/bundles")/spec["readinessKey"]/"m2"
    if not bundled.is_dir(): raise ValueError("Maven dependency bundle unavailable")
    repo.mkdir()
    for coords in ("org/codehaus/plexus/plexus-utils", "org/codehaus/plexus/plexus", "org/sonatype/oss/oss-parent"):
        source = bundled / coords
        if source.is_dir():
            shutil.copytree(source, repo / coords, dirs_exist_ok=True)
    for marker in ("unconditional","plain","excluded","gated"): local(repo,marker)
    plugin(repo,folder/"observer/CalibrationMojo.java",work,jdk)
    home = distribution(work,spec["revisions"][side],cp)
    env = {"PATH":str(jdk/"bin")+":/usr/bin:/bin","JAVA_HOME":str(jdk),"HOME":str(work/"home"),"LC_ALL":"C.UTF-8"}
    def fixture(name, packaging, gate, sentinel):
        return ("<profile><id>"+name+"</id><activation><packaging>"+packaging+"</packaging>"+gate
                +"</activation><dependencies>"+dep(sentinel)+"</dependencies></profile>")
    body = ("<dependencies>"+dep("unconditional")+"</dependencies><profiles>"
            +fixture("plain-match","jar","","plain")+fixture("nonmatch","war","","excluded")
            +fixture("mixed","jar","<jdk>[21,22)</jdk>","gated")+"</profiles>")
    (producer/"pom.xml").write_text(pom("product",body,"4.1.0"))
    (control/"pom.xml").write_text(pom("positive","<dependencies>"+dep("unconditional")+"</dependencies>"))
    baseline = run(OLDER,jdk,repo,control,"resolve",env)
    if (control/"readback").is_file():baseline["sentinels"]=(control/"readback").read_text().splitlines()
    result = {"older":"3.10.0","control":baseline,"producer":run(home,jdk,repo,producer,"capture",env)}
    if not (producer/"readback").is_file():
        result["firstFailedOperation"]="capture the attached consumer POM from the original Maven CLI"
        return result
    raw=(producer/"readback").read_bytes()
    result.update(emittedPom=base64.b64encode(raw).decode(),pomSha256=hashlib.sha256(raw).hexdigest(),serialized=parse_pom(raw))
    product=local(repo,"product")
    (product/"product-1.pom").write_bytes(raw)
    (consumer/"pom.xml").write_text(pom("reader","<dependencies>"+dep("product")+"</dependencies>"))
    result["consumer"]=run(OLDER,jdk,repo,consumer,"resolve",env)
    if (consumer/"readback").is_file():result["consumer"]["sentinels"]=(consumer/"readback").read_text().splitlines()
    else:result["firstFailedOperation"]="resolve the published consumer POM with Maven 3.10.0"
    return result
