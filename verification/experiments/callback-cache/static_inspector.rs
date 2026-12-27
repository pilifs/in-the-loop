//! Static, solver-free inspector for Q180 (`verification/experiments/callback-cache/`).
//!
//! Computes production `closure::closure`, `closure::cache_version_digest`, `impact::roots`, `impact::impact`,
//! `reuse::property_claim`, and `spec::cache::key` on two separately compiled class directories without invoking
//! `property::run`, `equivalence::run`, JBMC, or CaDiCaL.

use std::env;
use std::path::{Path, PathBuf};

use jvmcontract::bmc::gaps::GapMode;
use jvmcontract::classfile::MemberRef;
use jvmcontract::closure::{self, Configuration};
use jvmcontract::digest::sha256_hex;
use jvmcontract::impact::{self, Claim};
use jvmcontract::property::Options;
use jvmcontract::reuse;
use jvmcontract::spec::cache;
use jvmcontract::Engine;
use serde_json::{json, Value};

fn parse_member(cp: &jvmcontract::classpath::ClassPath, target: &str) -> Result<MemberRef, String> {
    let (class_internal, _) = jvmcontract::verifier::parse_target(target)
        .ok_or_else(|| format!("invalid target {target}"))?;
    let class = cp
        .application(&class_internal)
        .map_err(|e| e.to_string())?
        .ok_or_else(|| format!("missing application class {class_internal}"))?;
    let method = jvmcontract::verifier::select_method(&class, target)?;
    Ok(MemberRef::new(&class_internal, &method.name, &method.descriptor))
}

fn inspect_build(
    classes_dir: &Path,
    target: &str,
    assert_expr: &str,
    unwind: u32,
    max_array_length: u32,
    jvmcontract_bin_sha: &str,
) -> Result<Value, String> {
    let cp = closure::build_class_path(&[classes_dir]).map_err(|e| e.to_string())?;
    let member = parse_member(&cp, target)?;
    let cfg = Configuration::none();
    let clos = closure::closure(&cp, &member, &cfg);
    let impact_roots = impact::roots(&cp, target)?;
    let public_version_digest = closure::version_digest(&cp, &impact_roots, &cfg);

    let mut opts = Options::new(&[classes_dir.to_path_buf()], target);
    opts.engine = Engine::Native;
    opts.gaps = GapMode::Strict;
    opts.unwind = unwind;
    opts.max_array_length = max_array_length;
    opts.assert = Some(assert_expr.to_string());
    opts.jbmc = "/nonexistent/jbmc".into();

    let raw_claim = reuse::property_claim(&opts)
        .map_err(|u| u.to_string())?
        .ok_or_else(|| format!("property_claim returned None for {target}"))?;
    let version_digest = raw_claim.closures.after.clone();
    let inspector_key = cache::key(&raw_claim).map_err(|u| u.to_string())?.0;

    let mut cli_claim = raw_claim;
    cli_claim.tools.binary = jvmcontract_bin_sha.to_string();
    let cli_key = cache::key(&cli_claim).map_err(|u| u.to_string())?.0;
    let claim_val = serde_json::to_value(&cli_claim).map_err(|e| e.to_string())?;
    let projected = cache::projection(&claim_val).map_err(|u| u.to_string())?;
    let projected_text = format!("{}\n{}", cache::PROJECTION, cache::canonical(&projected));

    Ok(json!({
        "classes_dir": classes_dir.display().to_string(),
        "target": target,
        "method_id": closure::method_id(&member),
        "impact_roots": impact_roots.iter().map(closure::method_id).collect::<Vec<_>>(),
        "closure_root": clos.root.clone(),
        "closure_parts": clos.parts.clone(),
        "closure_digest": clos.digest(),
        "version_digest": public_version_digest,
        "cache_version_digest": version_digest,
        "inspector_claim_key": inspector_key,
        "jvmcontract_binary_sha256": jvmcontract_bin_sha,
        "jvmcontract_claim_key": cli_key,
        "canonical_claim": claim_val,
        "canonical_claim_projected_text": projected_text,
    }))
}

fn diff_non_code_fields(a: &Value, b: &Value) -> Vec<String> {
    let mut diffs = Vec::new();
    for key in ["contract", "domain", "observations", "correspondence", "environment", "bounds", "assumptions", "tools"] {
        if a.get(key) != b.get(key) {
            diffs.push(key.to_string());
        }
    }
    if a.pointer("/closures/before") != b.pointer("/closures/before") {
        diffs.push("closures.before".to_string());
    }
    diffs
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let mut before: Option<PathBuf> = None;
    let mut after: Option<PathBuf> = None;
    let mut target: Option<String> = None;
    let mut assert_expr: Option<String> = None;
    let mut jvmcontract_bin: Option<PathBuf> = None;
    let mut unwind: u32 = 16;
    let mut max_array_length: u32 = 8;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--before" => {
                before = args.get(i + 1).map(PathBuf::from);
                i += 2;
            }
            "--after" => {
                after = args.get(i + 1).map(PathBuf::from);
                i += 2;
            }
            "--target" => {
                target = args.get(i + 1).cloned();
                i += 2;
            }
            "--assert" => {
                assert_expr = args.get(i + 1).cloned();
                i += 2;
            }
            "--jvmcontract-bin" => {
                jvmcontract_bin = args.get(i + 1).map(PathBuf::from);
                i += 2;
            }
            "--unwind" => {
                unwind = args.get(i + 1).and_then(|s| s.parse().ok()).expect("u32 unwind");
                i += 2;
            }
            "--max-array-length" => {
                max_array_length = args.get(i + 1).and_then(|s| s.parse().ok()).expect("u32 max-array-length");
                i += 2;
            }
            other => {
                eprintln!("unknown argument: {other}");
                std::process::exit(2);
            }
        }
    }

    let before = before.expect("--before DIR required");
    let after = after.expect("--after DIR required");
    let target = target.expect("--target PKG.CLASS#METHOD required");
    let assert_expr = assert_expr.expect("--assert EXPR required");
    let bin_path = jvmcontract_bin.expect("--jvmcontract-bin FILE required");
    let bin_bytes = std::fs::read(&bin_path).unwrap_or_else(|e| panic!("cannot read {}: {e}", bin_path.display()));
    let bin_sha = format!("sha256:{}", sha256_hex(&bin_bytes));

    let rep_a = inspect_build(&before, &target, &assert_expr, unwind, max_array_length, &bin_sha)
        .unwrap_or_else(|e| panic!("build A static inspection failed: {e}"));
    let rep_b = inspect_build(&after, &target, &assert_expr, unwind, max_array_length, &bin_sha)
        .unwrap_or_else(|e| panic!("build B static inspection failed: {e}"));

    let cp_a = closure::build_class_path(&[before.as_path()]).unwrap();
    let cp_b = closure::build_class_path(&[after.as_path()]).unwrap();
    let member_a = parse_member(&cp_a, &target).unwrap();
    let member_b = parse_member(&cp_b, &target).unwrap();
    let clos_a = closure::closure(&cp_a, &member_a, &Configuration::none());
    let clos_b = closure::closure(&cp_b, &member_b, &Configuration::none());
    let part_changes = clos_a.changes(&clos_b);
    let imp = impact::impact(&cp_a, &cp_b, &Configuration::none(), &Configuration::none(), &[Claim::new(&target)]);
    let rendered = imp.render();
    let non_code_diffs = diff_non_code_fields(&rep_a["canonical_claim"], &rep_b["canonical_claim"]);

    let out = json!({
        "target": target,
        "assert_expr": assert_expr,
        "unwind": unwind,
        "max_array_length": max_array_length,
        "gaps_mode": "strict",
        "code_digest_equal": rep_a["cache_version_digest"] == rep_b["cache_version_digest"],
        "jvmcontract_claim_key_equal": rep_a["jvmcontract_claim_key"] == rep_b["jvmcontract_claim_key"],
        "closure_changes_a_to_b": serde_json::to_value(&part_changes).unwrap(),
        "impact_report": serde_json::to_value(&imp).unwrap(),
        "impact_rendered": rendered,
        "non_code_claim_differences": non_code_diffs,
        "build_a": rep_a,
        "build_b": rep_b,
    });
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
}
