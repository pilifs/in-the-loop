//! Archive and content identity. Canonicalization is shared by member diffs and
//! the versioned CLI. A directory member contributes its actual uncompressed bytes.
use crate::{digest::sha256_hex, zip::ZipArchive, Error};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::Path;
use std::thread;

pub const SCHEMA: &str = "jvmcontract-archive-id/v1";
pub type Members = BTreeMap<String, String>;

fn parallelism(n: usize) -> Result<usize, Error> {
    if n > 64 { return Err(Error::new("at most 64 hashing workers")); }
    Ok(if n == 0 { thread::available_parallelism().map_or(1, usize::from).min(8) } else { n })
}

fn collect(zip: &ZipArchive, jobs: usize) -> Result<Members, Error> {
    if zip.duplicate_names { return Err(Error::new("zip: duplicate member name")); }
    let names: Vec<_> = zip.names().collect();
    let chunk = names.len().div_ceil(parallelism(jobs)?).max(128);
    let parts = thread::scope(|pool| {
        let handles: Vec<_> = names.chunks(chunk).map(|part| pool.spawn(move || {
            part.iter().map(|&name| Ok((name.to_owned(), zip.member_digest(name)?))).collect::<Result<Vec<_>, Error>>()
        })).collect();
        handles.into_iter().map(|h| h.join().map_err(|_| Error::new("archive reader stopped"))?)
            .collect::<Result<Vec<_>, Error>>()
    })?;
    Ok(parts.into_iter().flatten().collect())
}

pub fn members(file: &Path, jobs: usize) -> Result<Members, Error> {
    collect(&ZipArchive::open(file)?, jobs)
}

// Python's historical json.dumps(..., separators=(",", ":")) uses lower-case
// escapes for every non-ASCII UTF-16 unit, including each half of a surrogate pair.
fn canonical(rows: &Members) -> String {
    use std::fmt::Write;
    let mut list = String::new();
    list.push('[');
    for (index, (name, hash)) in rows.iter().enumerate() {
        if index != 0 { list.push(','); }
        list.push('[');
        for unit in serde_json::to_string(name).unwrap().encode_utf16() {
            if unit >= 127 { write!(&mut list, "\\u{unit:04x}").unwrap(); }
            else { list.push(unit as u8 as char); }
        }
        write!(&mut list, ",\"{hash}\"]").unwrap();
    }
    list.push(']');
    list
}

pub fn identity(file: &Path, include: bool, jobs: usize) -> Result<Value, Error> {
    let zip = ZipArchive::open(file)?;
    let workers = parallelism(jobs)?;
    let (archive, members) = if workers == 1 || zip.byte_len() < 1 << 20 {
        (zip.sha256(), collect(&zip, workers)?)
    } else {
        thread::scope(|pool| {
            let hash = pool.spawn(|| zip.sha256());
            let members = collect(&zip, workers - 1)?;
            Ok::<_, Error>((hash.join().map_err(|_| Error::new("archive digest stopped"))?, members))
        })?
    };
    let hash = sha256_hex(canonical(&members).as_bytes());
    let mut result = json!({"schema":SCHEMA, "sha256":archive, "bytes":zip.byte_len(),
        "entries":{"count":members.len(), "sha256":hash}});
    if include {
        result["members"] = Value::Object(members.into_iter().map(|(k,v)| (k,Value::String(v))).collect());
    }
    Ok(result)
}

pub fn diff(first: &Path, second: &Path, ignore_manifest: bool) -> Result<Value, Error> {
    let mut a = members(first, 0)?;
    let mut b = members(second, 0)?;
    if ignore_manifest {
        for list in [&mut a, &mut b] { list.retain(|n, _| !n.eq_ignore_ascii_case("META-INF/MANIFEST.MF")); }
    }
    Ok(json!({
        "added":b.keys().filter(|k| !a.contains_key(*k)).collect::<Vec<_>>(),
        "removed":a.keys().filter(|k| !b.contains_key(*k)).collect::<Vec<_>>(),
        "changed":a.keys().filter(|k| b.get(*k).is_some_and(|v| v != &a[*k])).collect::<Vec<_>>(),
        "ignoreManifest":ignore_manifest
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn member_names_use_python_ascii_json_even_for_supplementary_characters() {
        let rows = Members::from([("A\"\n".into(),"0".into()), ("é😀".into(),"1".into())]);
        assert_eq!(canonical(&rows), r#"[["A\"\n","0"],["\u00e9\ud83d\ude00","1"]]"#);
    }
}
