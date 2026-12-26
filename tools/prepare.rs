use std::{env, fs, path::PathBuf, process::Command};

fn main() {
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let home = env::var_os("HIDDEN_UCD").unwrap_or_else(|| ".cache/ucd".into());
    println!("cargo:rerun-if-env-changed=HIDDEN_UCD");
    for path in ["src/lib.rt", "tools/tables.py", "tools/unicode.sha256"] {
        println!("cargo:rerun-if-changed={path}");
    }
    println!("cargo:rerun-if-changed={}", PathBuf::from(&home).display());

    // Contracts are single lines. Fail at build time on unknown directives.
    let source = fs::read_to_string("src/lib.rt").unwrap();
    let mut rust = String::new();
    for line in source.lines() {
        if line.starts_with("    ensures ") {
            assert!(line.ends_with('}'));
        } else if !matches!(
            line,
            "#![targets(\"x86_64-linux\")]" | "#![total]" | "#[partial]"
        ) {
            rust.push_str(line);
            rust.push('\n');
        }
    }
    fs::write(out.join("scan.rs"), rust).unwrap();
    let status = Command::new("python3")
        .arg("-I")
        .arg("tools/tables.py")
        .arg(home)
        .arg(out)
        .status()
        .unwrap();
    assert!(
        status.success(),
        "check the Unicode files with tools/tables.py"
    );
}
