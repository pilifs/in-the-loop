//! The class bindings of a prepared revision, answered in one process: for each class asked about, the exact class
//! file the checker inspects on an ordered class path and the bound runtime ([`ClassPath::bind`]), or the typed
//! refusal; for a method asked about, whether that class file declares it; and, for a JAR asked about, which entry
//! stands for each logical name. `jvmcontract class-bindings` is the command; the target workflow asks once for a
//! verifier launch, whatever the number of sides, classes or selectors.
//!
//! The request, JSON:
//!
//! ```json
//! {"sides": {"fix": {"classpath": ["prepare/fix/app.jar", "prepare/fix/dep.jar"],
//!                    "classes": [{"class": "fixture.Gate", "method": "marker", "descriptor": "()I"}],
//!                    "listEntries": [0]}}}
//! ```
//!
//! The runtime is the process's: `JAVA_HOME`, `JVMCONTRACT_JAR_RELEASE` for the release multi-release lookup is
//! bound to, and `JVMCONTRACT_CLASS_OBSERVATIONS` for what a JVM was seen to load.

use std::collections::BTreeMap;
use std::path::Path;

use serde::Deserialize;
use serde_json::{json, Value};

use crate::classfile::ClassFile;
use crate::classpath::ClassPath;
use crate::Error;

pub const SCHEMA: &str = "jvmcontract-class-bindings/v1";

#[derive(Deserialize)]
pub struct Request {
    pub sides: BTreeMap<String, Side>,
}

#[derive(Deserialize)]
pub struct Side {
    /// The class path, in order: directories and JARs.
    pub classpath: Vec<String>,
    #[serde(default)]
    pub classes: Vec<Asked>,
    /// Positions in `classpath` of the JARs whose logical entries are wanted.
    #[serde(default, rename = "listEntries")]
    pub list_entries: Vec<usize>,
    /// Ask whether the stock command can inspect the same application members on this release.
    #[serde(default, rename = "qualifyStock")]
    pub qualify_stock: bool,
    /// Ordered resources on the same application classpath. The manifest
    /// additionally includes unfolded attributes for each of its sections.
    #[serde(default)]
    pub resources: Vec<String>,
    /// Compare physical member contents of two class path JARs.
    #[serde(default, rename = "memberDiff")]
    pub member_diff: Option<[usize; 2]>,
    #[serde(default, rename = "ignoreManifest")]
    pub ignore_manifest: bool,
}

#[derive(Deserialize)]
pub struct Asked {
    /// The class, dotted or in internal form.
    pub class: String,
    #[serde(default)]
    pub method: Option<String>,
    /// The method's JVM descriptor; without it every overload is listed and none is chosen.
    #[serde(default)]
    pub descriptor: Option<String>,
}

/// The answer to a request: every side's bindings in the order asked.
pub fn answer(request: &Request) -> Result<Value, Error> {
    let mut sides = serde_json::Map::new();
    let mut bound = None;
    for (name, side) in &request.sides {
        let mut cp = ClassPath::new();
        for entry in &side.classpath {
            cp.add(Path::new(entry))?;
        }
        let cp = cp.with_default_jdk();
        bound = cp.bound_release();
        let bindings: Vec<Value> = side.classes.iter().map(|asked| bind(&cp, asked)).collect::<Result<_, _>>()?;
        let mut entries = serde_json::Map::new();
        for &index in &side.list_entries {
            let Some((manifest, logical)) = cp.logical_entries(index) else {
                return Err(Error::new(format!("side {name}: class path entry {index} is not a JAR")));
            };
            entries.insert(index.to_string(), json!({ "manifest": manifest, "entries": logical, "directJarEquivalence": true }));
        }
        let mut side_answer = json!({ "bindings": bindings, "entries": entries });
        if !side.resources.is_empty() {
            let mut resources = serde_json::Map::new();
            for name in &side.resources {
                if !safe_name(name) { return Err(Error::new("invalid relative resource name")); }
                let mut found = Vec::new();
                for (provider, bytes) in cp.resources(name)? {
                    let mut record = json!({"provider":provider,"sha256":crate::digest::sha256_hex(&bytes),
                        "bytes":bytes.len(),"text":std::str::from_utf8(&bytes).ok()});
                    if name.eq_ignore_ascii_case("META-INF/MANIFEST.MF") {
                        record["sections"] = manifest(&bytes)?;
                    }
                    found.push(record);
                }
                resources.insert(name.to_owned(), Value::Array(found));
            }
            side_answer["resources"] = Value::Object(resources);
        }
        if let Some([a,b]) = side.member_diff {
            let jar = |i| side.classpath.get(i).map(Path::new).ok_or_else(|| Error::new("missing class path entry"));
            side_answer["memberDiff"] = crate::archive_id::diff(jar(a)?, jar(b)?, side.ignore_manifest)?;
        }
        if side.qualify_stock {
            side_answer["stockQualification"] = match cp.jbmc_multi_release_gap() {
                Some(problem) => json!({"status": "unqualified", "reason": problem}),
                None => json!({"status": "ordinary class members"}),
            };
        }
        sides.insert(name.clone(), side_answer);
    }
    let home = crate::classpath::binding_java_home().map(|h| h.display().to_string());
    let mut answer = json!({ "schema": SCHEMA, "bound_release": bound, "java_home": home, "sides": sides });
    if let Some(home) = crate::classpath::binding_java_home() {
        if let Some(archive) = crate::classpath::legacy_boot_archive(&home) {
            answer["bootstrap"] = json!({"archive": archive, "sha256": crate::zip::ZipArchive::open(&archive)?.sha256(),
                "releaseSha256": crate::digest::sha256_hex(&std::fs::read(home.join("release"))?)});
        }
    }
    Ok(answer)
}

fn bind(cp: &ClassPath, asked: &Asked) -> Result<Value, Error> {
    let internal = asked.class.replace('.', "/");
    let binding = match cp.bind(&internal) {
        Ok(binding) => binding,
        Err(refusal) => return Ok(json!({ "class": refusal.class, "refused": refusal })),
    };
    let mut out = serde_json::to_value(&binding).map_err(|e| Error::new(e.to_string()))?;
    if let Some(method) = &asked.method {
        let bytes = cp.bound_bytes(&binding)?;
        let class = ClassFile::parse(&bytes).map_err(|e| Error::new(format!("{} in {}: {e}", binding.selected.entry, binding.selected.provider)))?;
        if class.name != internal {
            return Err(Error::new(format!("{} in {} is the class {}, not {}", binding.selected.entry, binding.selected.provider, class.name.replace('/', "."), binding.class)));
        }
        let overloads: Vec<&str> = class.methods_named(method).map(|m| m.descriptor.as_str()).collect();
        let found = match &asked.descriptor {
            Some(descriptor) => class.method(method, descriptor),
            None => class.methods_named(method).next().filter(|_| overloads.len() == 1),
        };
        out["method"] = json!({
            "name": method,
            "descriptor": found.map(|m| m.descriptor.clone()).or_else(|| asked.descriptor.clone()),
            "declared": found.is_some(),
            "access": found.map(|m| m.access),
            "static": found.map(|m| m.is_static()),
            "overloads": overloads,
        });
    }
    Ok(out)
}

pub(crate) fn safe_name(name: &str) -> bool {
    !name.split('/').any(|part| part.is_empty() || part == "." || part == ".." || part.contains(['\\', ':', '\0']))
}

// Unfold the raw bytes first. A line boundary may split a UTF-8 character.
fn manifest(bytes: &[u8]) -> Result<Value, Error> {
    let mut sections = Vec::new();
    let mut section = Vec::<Vec<u8>>::new();
    let mut lines = bytes.split_inclusive(|&b| b == b'\n' || b == b'\r').peekable();
    while let Some(raw) = lines.next() {
        if raw.last() == Some(&b'\r') && lines.peek().is_some_and(|s| *s == b"\n") { lines.next(); }
        let line = raw.strip_suffix(b"\r").or_else(|| raw.strip_suffix(b"\n")).unwrap_or(raw);
        if line.is_empty() {
            if !section.is_empty() { sections.push(std::mem::take(&mut section)); }
        } else if let Some(tail) = line.strip_prefix(b" ") {
            section.last_mut().ok_or_else(|| Error::new("manifest starts with a continuation"))?.extend(tail);
        } else { section.push(line.to_vec()); }
    }
    if !section.is_empty() { sections.push(section); }
    let mut result = Vec::new();
    for lines in sections {
        let mut fields = Vec::new();
        for line in lines {
            let text = std::str::from_utf8(&line).map_err(|_| Error::new("manifest is not UTF-8"))?;
            let (key, value) = text.split_once(": ").ok_or_else(|| Error::new("malformed manifest attribute"))?;
            fields.push(json!({"name":key, "value":value}));
        }
        result.push(fields);
    }
    Ok(json!(result))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn manifest_folds_raw_bytes_and_keeps_named_sections_in_order() {
        let row = manifest(b"Version: 1\r\nTest: \xc3\r\n \xa9\r\n\r\nName: file\nTest: next\n").unwrap();
        assert_eq!(row[0][1]["value"], "é");
        assert_eq!(row[1][1]["value"], "next");
        assert!(manifest(b" continuation").is_err());
        assert!(!safe_name("../dir"));
    }
}
