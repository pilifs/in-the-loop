//! Disposable rows derived from one source. One atomic tip names both
//! their digest-checked tables and the exact position they cover.
use crate::{folder, private, rows::{self, Layers, Listing}, Result};
use serde::{de::DeserializeOwned, Serialize};
use serde_json::value::to_raw_value;
use std::{fs::{File, TryLockError}, path::{Path, PathBuf}};

pub struct Index<C> {
    dir: PathBuf,
    writer: Option<File>,
    rows: Layers,
    pub cursor: Option<C>,
}

impl<C: Serialize + DeserializeOwned> Index<C> {
    /// Use a separate, versioned name for each projection and its rules.
    /// A missing or damaged checkpoint starts an isolated rebuild.
    pub fn open(dir: &Path, name: &str) -> Result<Self> {
        if !private(dir, true)? || name.is_empty() || !name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-') {
            return Err("invalid projection directory".into());
        }
        let dir = dir.join(name);
        folder(&dir)?;
        // The tip is replaced atomically. Even while another process
        // writes, opened immutable tables stay usable after cleanup. If
        // cleanup races the open itself, rebuild privately from source.
        let lock = rows::lock(&dir)?;
        let writer = match lock.try_lock() {
            Ok(()) => Some(lock),
            Err(TryLockError::WouldBlock) => None,
            Err(TryLockError::Error(error)) => return Err(error.into()),
        };
        let saved = rows::load::<(C, Vec<Listing>)>(&dir.join("tip")).ok().and_then(|(cursor, tables)| {
            if tables.iter().any(|t| t.name.strip_suffix(".table").is_none_or(|id| {
                id.len() != 32 || !id.bytes().all(|b| b.is_ascii_hexdigit())
            })) { return None; }
            Some((Some(cursor), Layers::open(&dir, &tables).ok()?))
        });
        let (cursor, rows) = match saved {
            Some(saved) => saved,
            None => (None, Layers::open(&dir, &[])?),
        };
        Ok(Self { dir, writer, rows, cursor })
    }

    /// Forget even the oldest table. Nothing on disk changes until commit.
    pub fn clear(&mut self) -> Result<()> {
        self.rows = Layers::open(&self.dir, &[])?;
        self.cursor = None;
        Ok(())
    }

    pub fn get<T: DeserializeOwned>(&self, key: &str) -> Result<Option<T>> {
        Ok(self.rows.get(key)?.map(|v| serde_json::from_str(v.get())).transpose()?)
    }

    /// Values of keys strictly extending the prefix, in key order.
    pub fn prefix<T: DeserializeOwned>(&self, prefix: &str) -> Result<Vec<T>> {
        self.range(prefix, prefix, None, 100_000)
    }

    /// Seek past the lower bound and stop at the inclusive upper bound.
    pub fn range<T: DeserializeOwned>(&self, prefix: &str, after: &str, through: Option<&str>, limit: usize) -> Result<Vec<T>> {
        let mut result = Vec::new();
        let mut from = after.to_owned();
        while let Some((key, value)) = self.rows.nearest(prefix, &from, true)? {
            if through.is_some_and(|end| key.as_str() > end) { break; }
            if result.len() >= limit { return Err("too many projection matches".into()); }
            result.push(serde_json::from_str(value.get())?);
            from = key;
        }
        Ok(result)
    }

    pub fn put(&mut self, key: String, value: &impl Serialize) -> Result<()> {
        self.rows.recent.insert(key, Some(to_raw_value(value)?));
        Ok(())
    }

    pub fn remove(&mut self, key: String) { self.rows.recent.insert(key, None); }

    /// A concurrent reader advances only its own view. The process with
    /// the lock publishes the cursor and new tables in one rename.
    pub fn commit(&mut self, cursor: C) -> Result<()> {
        if self.writer.is_some() {
            let tables = self.rows.compact()?;
            let rows = Layers::open(&self.dir, &tables)?;
            rows::save(&self.dir, "tip", &(&cursor, &tables))?;
            self.rows = rows;
            let _ = rows::sweep(&self.dir, Some(("", &tables)));
        }
        self.cursor = Some(cursor);
        Ok(())
    }
}
