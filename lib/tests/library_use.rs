//! Use jvmcontract from Rust. Replace example_classes() with the directory
//! containing your compiled classes or a JAR and select your own target.

use jvmcontract::{capabilities, classpath::ClassPath, verifier::Verifier};

#[test]
fn derive_a_boolean_contract() -> Result<(), Box<dyn std::error::Error>> {
    let classes = example_classes()?;
    let mut cp = ClassPath::new();
    cp.add(classes.path())?;

    let result = Verifier::new(&cp).derive("Example#negate");
    let contract = result.contract.ok_or_else(|| result.problem.unwrap_or_else(|| "missing contract".into()))?;
    assert_eq!(contract.cases, [
        ("negate(false)".into(), "true".into()),
        ("negate(true)".into(), "false".into()),
    ]);
    println!("{}", contract.render());

    let report = capabilities::analyse_classpath(&cp)?;
    assert_eq!(report.classes, 1);
    assert!(report.uses.is_empty());
    println!("{}", report.render("example"));

    // A missing method has no contract. Preserve the diagnostic for the caller.
    let missing = Verifier::new(&cp).derive("Example#absent");
    assert!(missing.contract.is_none());
    assert!(missing.problem.as_deref().is_some_and(|reason| reason.contains("absent")));
    Ok(())
}

/// Build the equivalent of `static boolean negate(boolean b) { return !b; }`
/// without starting a compiler or depending on a local JDK.
fn example_classes() -> std::io::Result<tempfile::TempDir> {
    use jvmcontract::classfile::writer::{ClassWriter, CodeBuilder, MethodWriter};
    use jvmcontract::classfile::{flags, Kind};

    let mut class = ClassWriter::new("Example");
    let mut code = CodeBuilder::new();
    code.load(Kind::Int, 0);
    code.iconst(1);
    code.op(0x82); // ixor
    code.return_(Some(Kind::Int));
    class.methods.push(MethodWriter {
        access: flags::PUBLIC | flags::STATIC,
        name: "negate".into(),
        descriptor: "(Z)Z".into(),
        code: Some(code),
    });
    let classes = tempfile::tempdir()?;
    std::fs::write(classes.path().join("Example.class"), class.to_bytes())?;
    Ok(classes)
}
