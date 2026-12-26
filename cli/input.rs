use crate::scan;
use std::fs::{File, OpenOptions};
use std::io::{self, Read};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::Path;

pub const MAX_BYTES: u64 = 128 * 1024 * 1024;

pub fn read(path: &Path) -> io::Result<Vec<u8>> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let start = stamp(&file)?;
    if start.0 > MAX_BYTES {
        return Err(io::Error::other("over 128 MiB"));
    }
    let bytes = complete(&file, start.0 as usize)?;
    if stamp(&file)? != start {
        return Err(io::Error::other("changed during read"));
    }
    Ok(bytes)
}

fn stamp(file: &File) -> io::Result<(u64, i64, i64, i64, i64)> {
    let m = file.metadata()?;
    if !m.is_file() {
        return Err(io::Error::other("not a regular file"));
    }
    Ok((
        m.len(),
        m.mtime(),
        m.mtime_nsec(),
        m.ctime(),
        m.ctime_nsec(),
    ))
}

pub fn complete(mut reader: impl Read, declared: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(declared)
        .map_err(io::Error::other)?;
    let mut chunk = [0u8; 65536];
    loop {
        match reader.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) if scan::feed(&mut bytes, &chunk[..n], declared) => (),
            Ok(_) => return Err(io::Error::other("longer than declared")),
            Err(e) if e.kind() == io::ErrorKind::Interrupted => (),
            Err(e) => return Err(e),
        }
    }
    if bytes.len() != declared {
        return Err(io::Error::other("short read"));
    }
    Ok(bytes)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Broken;
    impl Read for Broken {
        fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
            Err(io::Error::other("injected read failure"))
        }
    }

    #[test]
    fn check_eof_even_after_declared_size() {
        assert!(complete((&b"a"[..]).chain(Broken), 1).is_err());
        assert!(complete(&b"a"[..], 2).is_err());
        assert!(complete(&b"ab"[..], 1).is_err());
        let mut bytes = vec![1; 65535];
        bytes.extend_from_slice(&[0xf3, 0xa0, 0x84, 0x80]);
        assert_eq!(complete(&bytes[..], bytes.len()).unwrap(), bytes);
    }
}
