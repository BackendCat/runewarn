use crate::scan;
use std::collections::HashMap;

const PROPS: &[u8; 3 * 0x110000] = include_bytes!(concat!(env!("OUT_DIR"), "/props"));
const WORDS: &str = include_str!(concat!(env!("OUT_DIR"), "/sequences"));
const NAMES: &str = include_str!(concat!(env!("OUT_DIR"), "/names"));

type Row = (usize, u8, Vec<u8>);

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
            rows.entry(key).or_default().push((
                number() as usize,
                number() as u8,
                fields.next().unwrap().as_bytes().to_vec(),
            ));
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
        let left = before.chars().next_back().map(u32::from).unwrap_or(0);
        let rows = self.rows.get(&(code, left)).map_or(&[][..], Vec::as_slice);
        let (kinds, rest) = PROPS.split_at(0x110000);
        let (scripts, joins) = rest.split_at(0x110000);
        scan::classify(
            text.as_bytes(),
            rows,
            code,
            before,
            after,
            kinds,
            scripts,
            joins,
        )
    }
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
