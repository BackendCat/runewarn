use crate::scan;
use std::{env, fs, path::PathBuf};

fn splits(bytes: &[u8], valid: bool) {
    let flat = scan::scan(bytes, bytes.len(), bytes.len(), true);
    assert_eq!(flat.is_some(), valid, "{bytes:?}");
    for i in 0..=bytes.len() {
        let chunks = [bytes[..i].to_vec(), vec![], bytes[i..].to_vec()];
        assert_eq!(
            scan::scan_chunks(&chunks, bytes.len(), bytes.len(), true),
            flat
        );
    }
}

#[test]
fn boundaries() {
    for text in [
        "plain",
        "\u{1820}\u{180b}",
        "\u{1f469}\u{200d}\u{1f4bb}",
        "a\u{e0100}b\u{200f}",
    ] {
        splits(text.as_bytes(), true);
    }
    let chunks = [vec![65], vec![0xc3], vec![0x80]];
    assert!(scan::scan_chunks(&chunks, 2, 5, true).is_none());
    assert!(scan::scan_chunks(&chunks, 4, 5, true).is_none());
    let mut pending = vec![65];
    assert!(!scan::feed(&mut pending, &[1, 2], 2));
    assert_eq!(pending, [65]);
    assert!(scan::scan(&[0xc2, 0xad, 0xc2, 0xad], 4, 1, true).is_none());
}

#[test]
#[ignore = "run via tests/judge.py with independent external data"]
fn oracle() {
    let home = PathBuf::from(env::var_os("HIDDEN_ORACLE").unwrap());
    let go: Vec<(Vec<u8>, bool)> =
        serde_json::from_slice(&fs::read(home.join("go.json")).unwrap()).unwrap();
    assert_eq!(go.len(), 55);
    for (bytes, valid) in go {
        splits(&bytes, valid);
    }
    for sample in [
        "commenting-out.txt",
        "stretched-string.txt",
        "invisible-function.txt",
        "homoglyph-function.txt",
    ] {
        splits(&fs::read(home.join(sample)).unwrap(), true);
    }
    for name in [
        "sequences",
        "wrong-forms",
        "local",
        "invalid-context",
        "outside",
        "isolated",
    ] {
        for line in fs::read(home.join(name)).unwrap().split(|&b| b == b'\n') {
            splits(line, true);
        }
    }
    let flags = fs::read(home.join("flags")).unwrap();
    assert_eq!(flags.len(), 0x110000);
    let mut all = String::new();
    let mut narrow = vec![];
    let mut wide = vec![];
    for (n, flag) in flags.into_iter().enumerate() {
        let c = n as u32;
        let Some(ch) = char::from_u32(c) else {
            continue;
        };
        let at = all.len();
        all.push(ch);
        let hit = (at, all.len(), c);
        if flag == 1 {
            narrow.push(hit)
        }
        if flag != 0 {
            wide.push(hit)
        }
        assert_eq!(scan::marked(false, c), flag == 1, "U+{c:04X}");
        assert_eq!(scan::marked(true, c), flag != 0, "U+{c:04X}");
        let raw = &all.as_bytes()[at..];
        splits(raw, true);
        for n in 1..raw.len() {
            assert!(scan::scan(&raw[..n], n, 1, true).is_none());
        }
    }
    assert_eq!(all.chars().count(), 1_112_064);
    for (profile, want) in [(true, wide), (false, narrow)] {
        assert_eq!(
            scan::scan(all.as_bytes(), all.len(), want.len(), profile),
            Some(want)
        );
    }
}
