//! Detect stale local builds without running a compiler during offline replay.
#[path = "../src/digest/sha256.rs"]
#[allow(dead_code)]
mod digest;
use std::{fs, path::Path};

fn sources(dir: &Path, files: &mut Vec<String>) {
    for entry in fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        if path.is_dir() {
            sources(&path, files);
        } else if path.extension().is_some_and(|ext| ext == "rs") {
            files.push(path.to_str().unwrap().to_string());
        }
    }
}

fn main() {
    let mut files: Vec<_> = [
        "../Cargo.lock", "../Cargo.toml", "../sha/Cargo.toml", "Cargo.toml", "build.rs"
    ].into_iter().map(str::to_owned).collect();
    for dir in ["../src", "../sha/src", "src"] {
        println!("cargo:rerun-if-changed={dir}");
        sources(Path::new(dir), &mut files);
    }
    files.sort();
    let mut manifest = String::new();
    for path in files {
        println!("cargo:rerun-if-changed={path}");
        let sha = digest::sha256_hex(&fs::read(&path).unwrap());
        manifest.push_str(&format!("{path} {sha}\n"));
    }
    println!("cargo:rustc-env=ITL_SOURCES={}", digest::sha256_hex(manifest.as_bytes()));
}
