use crate::scan;
use std::collections::HashMap;

const PROPS: &[u8; 3 * 0x110000] = include_bytes!(concat!(env!("OUT_DIR"), "/props"));
const WORDS: &str = include_str!(concat!(env!("OUT_DIR"), "/sequences"));
const NAMES: &str = include_str!(concat!(env!("OUT_DIR"), "/names"));

struct Row {
    back: usize,
    form: u8,
    bytes: &'static [u8],
}

pub struct Tables {
    names: HashMap<u32, &'static str>,
    rows: HashMap<(u32, u32), Vec<Row>>,
}

impl Tables {
    pub fn load() -> Self {
        let mut rows = HashMap::<_, Vec<Row>>::new();
        for line in WORDS.lines() {
            let mut fields = line.split('\t');
            let mut number = || fields.next().unwrap().parse::<u32>().unwrap();
            let key = (number(), number());
            rows.entry(key).or_default().push(Row {
                back: number() as usize,
                form: number() as u8,
                bytes: fields.next().unwrap().as_bytes(),
            });
        }
        let names = NAMES
            .lines()
            .map(|line| {
                let (code, name) = line.split_once('\t').unwrap();
                (code.parse().unwrap(), name)
            })
            .collect();
        Self { names, rows }
    }

    pub fn name(&self, code: u32) -> &'static str {
        match self.names.get(&code) {
            Some(name) => name,
            None if scan::ignorable(code) => "RESERVED DEFAULT IGNORABLE",
            None => "NONCHARACTER",
        }
    }

    pub fn expected(&self, text: &str, (at, end, code): (usize, usize, u32)) -> bool {
        let before = &text[..at];
        let after = &text[end..];
        let mut preceding = before.chars().rev();
        let left = scalar(preceding.next());
        let right = scalar(after.chars().next());
        if let Some(rows) = self.rows.get(&(code, left)) {
            let form = shape(scalar(preceding.next()), right);
            if rows
                .iter()
                .any(|r| scan::listed(text.as_bytes(), at, r.bytes, r.back, r.form, form))
            {
                return true;
            }
        }

        let mut joining = left;
        let mut indic = false;
        if matches!(code, 0x200c | 0x200d) {
            joining = before
                .chars()
                .rev()
                .map(u32::from)
                .find(|&c| join(c) != b'T' || !matches!(kind(c), b'M' | b'N'))
                .unwrap_or(0);
            indic = conjunct(before, after, code);
        }
        let same = script(joining) != 0 && script(joining) == script(right);
        scan::local(
            code,
            at,
            left,
            right,
            join(joining),
            join(right),
            same,
            indic,
        )
    }
}

// EOF and NUL have no joining, letter or script properties.
fn scalar(ch: Option<char>) -> u32 {
    ch.map(u32::from).unwrap_or(0)
}

fn kind(c: u32) -> u8 {
    PROPS[c as usize]
}
fn script(c: u32) -> u8 {
    PROPS[0x110000 + c as usize]
}
fn join(c: u32) -> u8 {
    PROPS[0x220000 + c as usize]
}

fn letter(c: u32) -> u8 {
    if kind(c) == b'L' {
        script(c)
    } else {
        0
    }
}

fn shape(prev: u32, next: u32) -> u8 {
    let joins = |c| (0x1800..=0x18af).contains(&c) && join(c) == b'D';
    match (joins(prev), joins(next)) {
        (false, false) => 1,
        (false, true) => 2,
        (true, true) => 3,
        (true, false) => 4,
    }
}

// A conservative subset of UTS 39 A2 and B. Never skip a hidden mark.
fn conjunct(before: &str, after: &str, code: u32) -> bool {
    let mut left = before.chars().rev().map(u32::from);
    let v = left.find(|&c| kind(c) != b'N').unwrap_or(0);
    let base = left.find(|&c| !matches!(kind(c), b'M' | b'N')).unwrap_or(0);
    let following = after
        .chars()
        .map(u32::from)
        .find(|&c| code != 0x200c || kind(c) != b'N')
        .unwrap_or(0);
    let boundary = after.is_empty()
        || (following <= 127 && {
            let b = following as u8;
            b.is_ascii_whitespace() || (b.is_ascii_punctuation() && b != b'_')
        });
    let virama = if kind(v) == b'V' { script(v) } else { 0 };
    scan::conjunct(code, letter(base), virama, letter(following), boundary)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn expected_marks_need_context() {
        let tables = Tables::load();
        for (text, want) in [
            ("\u{feff}A", true),
            ("A\u{feff}", false),
            ("\u{2764}\u{fe0f}", true),
            ("A\u{fe0f}", false),
            ("\u{1f469}\u{200d}\u{1f4bb}", true),
            ("\u{1f469}\u{200d}X", false),
            ("\u{647}\u{200c}\u{627}", true),
            ("\u{915}\u{94d}\u{200d}\u{937}", true),
            ("\u{915}\u{94d}\u{200d}\u{93e}", false),
            ("\u{1820}\u{180b}", true),
            ("\u{1780}\u{17b4}", false),
            ("\u{1780}\u{200b}\u{1781}", true),
        ] {
            let hits = scan::scan(text.as_bytes(), text.len(), 5, true).unwrap();
            assert_eq!(hits.len(), 1);
            assert_eq!(tables.expected(text, hits[0]), want, "{hits:?}");
        }
    }
}
