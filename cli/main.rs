mod context;
mod input;
#[cfg(test)]
mod judges;
mod output;
mod scan {
    #![allow(dead_code)]
    include!(concat!(env!("OUT_DIR"), "/scan.rs"));
}

use context::Tables;
use ignore::gitignore::{Gitignore, GitignoreBuilder};
use output::{path_id, Event, Format, Kind, Location, Output};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::collections::HashSet;
use std::io::{self, BufWriter, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;

const LIMIT: usize = 262144;
const USAGE: &str = "hidden [--json | --sarif] [--all | --strict] [--dicp] [--gitignore]
       [--skip-binary]
       [--allow FILE] [--] PATH...
  --dicp         restrict to Default_Ignorable_Code_Point
  --all          include expected and allowed spans
  --strict       require raw clean and no skips
  --gitignore    honor .gitignore in directory arguments and descendants
  --skip-binary  accept named NUL-containing files outside scan scope
  --allow FILE   read reviewed JSON lines from outside the input tree
Exit 0 passes policy, 1 requires review, 2 indicates incomplete input or output.";

struct Options {
    format: Format,
    all: bool,
    strict: bool,
    wide: bool,
    ignore: bool,
    skip_binary: bool,
    allow: Option<PathBuf>,
    paths: Vec<PathBuf>,
}

#[derive(Deserialize, Hash, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct Approval {
    path: String,
    sha256: String,
    byte: usize,
    end: usize,
}

struct Reviewer<W> {
    options: Options,
    tables: Tables,
    approvals: HashSet<Approval>,
    matched: HashSet<Approval>,
    output: Output<W>,
}

fn main() -> ExitCode {
    match run() {
        Ok(n) => ExitCode::from(n),
        Err(e) => {
            eprintln!("hidden  {}", e.to_string().escape_default());
            ExitCode::from(2)
        }
    }
}

fn run() -> io::Result<u8> {
    let mut args = std::env::args_os().skip(1);
    let mut options = Options {
        format: Format::Text,
        all: false,
        strict: false,
        wide: true,
        ignore: false,
        skip_binary: false,
        allow: None,
        paths: Vec::new(),
    };
    while let Some(arg) = args.next() {
        match arg.to_str() {
            Some("--help" | "-h") => {
                println!("{USAGE}");
                return Ok(0);
            }
            Some("--") => {
                options.paths.extend(args.map(PathBuf::from));
                break;
            }
            Some("--json") if options.format == Format::Text => options.format = Format::Json,
            Some("--sarif") if options.format == Format::Text => options.format = Format::Sarif,
            Some("--dicp") => options.wide = false,
            Some("--gitignore") => options.ignore = true,
            Some("--skip-binary") => options.skip_binary = true,
            Some("--all") => options.all = true,
            Some("--strict") => {
                options.strict = true;
                options.all = true;
            }
            Some("--allow") if options.allow.is_none() => {
                options.allow = Some(
                    args.next()
                        .ok_or_else(|| io::Error::other("missing allow file"))?
                        .into(),
                );
            }
            _ if arg.as_encoded_bytes().starts_with(b"-") => {
                return Err(io::Error::other("bad option, see --help"))
            }
            _ => options.paths.push(arg.into()),
        }
    }
    if options.paths.is_empty() {
        return Err(io::Error::other("missing paths, see --help"));
    }
    let approvals = approvals(options.allow.as_deref())?;
    let paths = std::mem::take(&mut options.paths);
    let output = Output::open(BufWriter::new(io::stdout().lock()), options.format)?;
    let mut reviewer = Reviewer {
        options,
        approvals,
        tables: Tables::load(),
        matched: HashSet::new(),
        output,
    };
    for path in paths {
        reviewer.visit(&path, &mut Vec::new())?;
    }
    for stale in reviewer.approvals.difference(&reviewer.matched) {
        reviewer.output.emit(
            Event {
                path: &stale.path,
                name: "unmatched approval",
                kind: Kind::Stale,
                location: None,
            },
            true,
        )?;
    }
    reviewer.output.finish(
        reviewer.options.strict,
        reviewer.options.skip_binary,
        reviewer.options.wide,
    )
}

fn approvals(path: Option<&Path>) -> io::Result<HashSet<Approval>> {
    let mut entries = HashSet::new();
    if let Some(path) = path {
        let bytes = input::read(path)?;
        for row in std::str::from_utf8(&bytes)
            .map_err(io::Error::other)?
            .lines()
        {
            let item: Approval = serde_json::from_str(row)?;
            if item.byte >= item.end
                || item.path.is_empty()
                || item
                    .path
                    .bytes()
                    .any(|b| !b.is_ascii_alphanumeric() && !b"/._-%".contains(&b))
                || item.sha256.len() != 64
                || !item.sha256.bytes().all(|b| b.is_ascii_hexdigit())
                || !entries.insert(item)
            {
                return Err(io::Error::other("invalid or duplicate approval"));
            }
        }
    }
    Ok(entries)
}

impl<W: Write> Reviewer<W> {
    fn notice(&mut self, path: &Path, kind: Kind, name: &str) -> io::Result<()> {
        self.output.emit(
            Event {
                path: &path_id(path),
                kind,
                name,
                location: None,
            },
            true,
        )
    }

    fn visit(&mut self, path: &Path, rules: &mut Vec<Gitignore>) -> io::Result<()> {
        let info = match path.symlink_metadata() {
            Ok(m) => m,
            Err(e) => return self.notice(path, Kind::Error, &e.to_string()),
        };
        if rules
            .iter()
            .rev()
            .map(|r| r.matched(path, info.is_dir()))
            .find(|m| !m.is_none())
            .is_some_and(|m| m.is_ignore())
        {
            return self.notice(path, Kind::Ignored, "gitignore");
        }

        if info.is_dir() {
            return self.directory(path, rules);
        }
        if !info.is_file() {
            return self.notice(path, Kind::Error, "symlink or special file");
        }
        match input::read(path) {
            Ok(bytes) => self.inspect(path, &bytes),
            Err(e) => self.notice(path, Kind::Error, &e.to_string()),
        }
    }

    fn directory(&mut self, dir: &Path, rules: &mut Vec<Gitignore>) -> io::Result<()> {
        let depth = rules.len();
        if self.options.ignore {
            let path = dir.join(".gitignore");
            match load_ignore(dir, &path) {
                Ok(set) => rules.push(set),
                Err(e) if e.kind() == io::ErrorKind::NotFound => (),
                Err(_) => self.notice(&path, Kind::Error, "cannot read ignore rules")?,
            }
        }
        let entries = match dir.read_dir() {
            Ok(entries) => entries,
            Err(e) => {
                rules.truncate(depth);
                return self.notice(dir, Kind::Error, &e.to_string());
            }
        };
        let mut paths = Vec::new();
        for entry in entries {
            match entry {
                Ok(entry) => paths.push(entry.path()),
                Err(e) => self.notice(dir, Kind::Error, &e.to_string())?,
            }
        }
        paths.sort();
        for path in paths {
            if self.options.ignore && path.file_name().is_some_and(|name| name == ".git") {
                self.notice(&path, Kind::Ignored, "repository metadata")?;
            } else {
                self.visit(&path, rules)?;
            }
        }
        rules.truncate(depth);
        Ok(())
    }

    fn inspect(&mut self, path: &Path, bytes: &[u8]) -> io::Result<()> {
        if bytes.contains(&0) {
            return self.notice(path, Kind::Binary, "NUL byte");
        }
        let Some(hits) = scan::scan(bytes, bytes.len(), LIMIT, self.options.wide) else {
            let reason = match std::str::from_utf8(bytes) {
                Err(e) => format!("invalid UTF-8 at byte {}", e.valid_up_to()),
                Ok(_) => format!("more than {LIMIT} findings"),
            };
            return self.notice(path, Kind::Error, &reason);
        };
        self.output.counts.text += 1;
        if hits.is_empty() {
            return Ok(());
        }

        let text = std::str::from_utf8(bytes).map_err(io::Error::other)?;
        let path = path_id(path);
        let digest = format!("{:x}", Sha256::digest(bytes));
        let (mut cursor, mut line, mut column) = (0, 1, 1);
        let mut review = false;
        for span @ (byte, end, code) in hits {
            for ch in text[cursor..byte].chars() {
                if ch == '\n' {
                    line += 1;
                    column = 1;
                } else {
                    column += 1;
                }
            }
            cursor = byte;
            let kind = if self.tables.expected(text, span) {
                Kind::Expected
            } else if self.allowed(&path, &digest, byte, end) {
                Kind::Allowed
            } else {
                review = true;
                Kind::Review
            };
            let location = Location {
                line,
                column,
                byte,
                end,
                code: format!("U+{code:04X}"),
                sha256: &digest,
            };
            self.output.emit(
                Event {
                    path: &path,
                    kind,
                    name: self.tables.name(code),
                    location: Some(location),
                },
                kind == Kind::Review || self.options.all,
            )?;
        }
        if review {
            self.output.counts.review_files += 1;
        }
        Ok(())
    }

    fn allowed(&mut self, path: &str, digest: &str, byte: usize, end: usize) -> bool {
        if self.approvals.is_empty() {
            return false;
        }
        let key = Approval {
            path: path.into(),
            sha256: digest.into(),
            byte,
            end,
        };
        if !self.approvals.contains(&key) {
            return false;
        }
        self.matched.insert(key);
        true
    }
}

fn load_ignore(dir: &Path, path: &Path) -> io::Result<Gitignore> {
    let bytes = input::read(path)?;
    let mut builder = GitignoreBuilder::new(dir);
    for line in std::str::from_utf8(&bytes)
        .map_err(io::Error::other)?
        .lines()
    {
        builder.add_line(None, line).map_err(io::Error::other)?;
    }
    builder.build().map_err(io::Error::other)
}
