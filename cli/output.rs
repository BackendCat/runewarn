use serde::Serialize;
use serde_json::json;
use std::io::{self, Write};
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

#[derive(Clone, Copy, PartialEq)]
pub enum Format {
    Text,
    Json,
    Sarif,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Kind {
    Review,
    Expected,
    Allowed,
    Error,
    Binary,
    Ignored,
    Stale,
}

#[derive(Serialize)]
pub struct Location<'a> {
    pub line: usize,
    pub column: usize,
    pub byte: usize,
    pub end: usize,
    pub code: String,
    pub sha256: &'a str,
}

#[derive(Serialize)]
pub struct Event<'a> {
    pub path: &'a str,
    pub kind: Kind,
    pub name: &'a str,
    #[serde(flatten)]
    pub location: Option<Location<'a>>,
}

#[derive(Default, Serialize)]
pub struct Counts {
    pub text: usize,
    pub review_files: usize,
    pub review: usize,
    pub expected: usize,
    pub allowed: usize,
    pub binary: usize,
    pub ignored: usize,
    pub errors: usize,
    pub stale: usize,
}

pub struct Output<W> {
    sink: W,
    format: Format,
    emitted: bool,
    pub counts: Counts,
}

impl<W: Write> Output<W> {
    pub fn open(mut sink: W, format: Format) -> io::Result<Self> {
        match format {
            Format::Text => (),
            Format::Json => sink.write_all(br#"{"events":["#)?,
            Format::Sarif => sink.write_all(br#"{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"hidden"}},"columnKind":"unicodeCodePoints","results":["#)?,
        }
        Ok(Self {
            sink,
            format,
            emitted: false,
            counts: Counts::default(),
        })
    }

    pub fn emit(&mut self, event: Event, visible: bool) -> io::Result<()> {
        let totals = &mut self.counts;
        let label = match event.kind {
            Kind::Review => {
                totals.review += 1;
                "review"
            }
            Kind::Expected => {
                totals.expected += 1;
                "expected"
            }
            Kind::Allowed => {
                totals.allowed += 1;
                "allowed"
            }
            Kind::Error => {
                totals.errors += 1;
                "error"
            }
            Kind::Binary => {
                totals.binary += 1;
                "binary"
            }
            Kind::Ignored => {
                totals.ignored += 1;
                "ignored"
            }
            Kind::Stale => {
                totals.stale += 1;
                "stale"
            }
        };
        if !visible {
            return Ok(());
        }
        if self.format != Format::Text && self.emitted {
            self.sink.write_all(b",")?;
        }
        self.emitted = true;
        match self.format {
            Format::Text => match event.location {
                Some(loc) => writeln!(
                    self.sink,
                    "{}:{}:{}  bytes [{}..{})  {label}  {} {}",
                    event.path, loc.line, loc.column, loc.byte, loc.end, loc.code, event.name
                ),
                None => writeln!(self.sink, "{}  {label}  {}", event.path, event.name),
            },
            Format::Json => Ok(serde_json::to_writer(&mut self.sink, &event)?),
            Format::Sarif => {
                let level = match event.kind {
                    Kind::Error => "error",
                    Kind::Review | Kind::Stale => "warning",
                    _ => "note",
                };
                let mut place = json!({"artifactLocation":{"uri":event.path}});
                let mut message = event.name.to_owned();
                if let Some(loc) = &event.location {
                    place["region"] = json!({"startLine":loc.line, "startColumn":loc.column,
                        "byteOffset":loc.byte, "byteLength":loc.end-loc.byte});
                    message = format!("{} {message}", loc.code);
                }
                let row = json!({"ruleId":label, "level":level, "message":{"text":message},
                    "locations":[{"physicalLocation":place}], "properties":event});
                Ok(serde_json::to_writer(&mut self.sink, &row)?)
            }
        }
    }

    pub fn finish(mut self, strict: bool, skip_binary: bool, wide: bool) -> io::Result<u8> {
        let profile = if wide { "wide" } else { "dicp" };
        let c = &self.counts;
        let (status, exit) = if c.errors > 0 {
            ("incomplete", 2)
        } else if c.review + c.stale > 0
            || (c.binary > 0 && !skip_binary)
            || (strict && (c.text == 0 || c.allowed + c.expected + c.binary + c.ignored > 0))
        {
            ("review", 1)
        } else if c.binary + c.ignored > 0 || c.text == 0 {
            ("scoped", 0)
        } else if c.allowed + c.expected > 0 {
            ("accepted", 0)
        } else {
            ("clean", 0)
        };
        match self.format {
            Format::Text => writeln!(self.sink,
                "{status} ({profile})  {} text, {} review in {} files, {} expected, {} allowed, {} binary, {} ignored, {} errors, {} stale",
                c.text, c.review, c.review_files, c.expected, c.allowed, c.binary, c.ignored, c.errors, c.stale)?,
            Format::Json => writeln!(self.sink, "],\"profile\":\"{profile}\",\"status\":\"{status}\",\"counts\":{}}}",
                serde_json::to_string(c)?)?,
            Format::Sarif => writeln!(self.sink,
                "],\"properties\":{{\"profile\":\"{profile}\",\"status\":\"{status}\",\"counts\":{}}}}}]}}",
                serde_json::to_string(c)?)?,
        }
        self.sink.flush()?;
        Ok(exit)
    }
}

// A reversible ASCII path for terminals, JSON keys, and SARIF URIs.
pub fn path_id(path: &Path) -> String {
    use std::fmt::Write;
    let mut key = String::new();
    for &b in path.as_os_str().as_bytes() {
        if b.is_ascii_alphanumeric() || b"/._-".contains(&b) {
            key.push(b as char);
        } else {
            write!(key, "%{b:02X}").unwrap();
        }
    }
    key
}
