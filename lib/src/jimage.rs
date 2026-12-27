//! A reader for the JDK's `lib/modules` image (the `jimage` format), so that the JDK's own class files can be
//! consulted without starting a JVM: to resolve the hierarchy of JDK types, and to hand JBMC the real bytecode of
//! `java.lang.Math` instead of its models.
//!
//! The format (OpenJDK `imageFile.hpp`): a header, a redirect table and an offsets table of `table_length` entries
//! for perfect hashing, a location-attribute area, a string table, and the resources. Only the index (a few
//! megabytes) is read when the image is opened; each resource is read on demand. What opening derives from the index,
//! the table of every class, is built once per process for each index and shared by every image opened on the same
//! bytes (see [`JImage::open`]). A resource may be stored
//! compressed; the `zip` compressor (zlib) is supported, the string-sharing one is not, and uncompressed images,
//! which `jlink` produces by default, need neither.

use std::cell::{OnceCell, RefCell};
use std::collections::HashMap;
use std::fs::File;
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use crate::Error;

const MAGIC: u32 = 0xCAFE_DADA;
const HEADER_SIZE: usize = 7 * 4;
const HASH_MULTIPLIER: i32 = 0x0100_0193;

#[derive(Debug, Clone, Copy, Default)]
struct Location {
    module: u32,
    parent: u32,
    base: u32,
    extension: u32,
    offset: u64,
    compressed: u64,
    uncompressed: u64,
}

/// An open JDK image.
pub struct JImage {
    file: RefCell<File>,
    modules: PathBuf,
    /// The header and index: redirect table, offsets table, locations and strings.
    index: Arc<Vec<u8>>,
    little_endian: bool,
    locations_start: usize,
    strings_start: usize,
    offsets_start: usize,
    /// Class name (`java/lang/Object`) to the index of its location in the offsets table.
    classes: Arc<HashMap<String, u32>>,
    bootstrap_lookup: OnceCell<Option<String>>,
    resources: Arc<std::sync::OnceLock<Result<std::collections::HashSet<String>, Error>>>,
}

/// Matching file identities avoid rereading the index. A second file with
/// the same index can share its tables but reads resources on its own descriptor.
#[derive(Clone)]
struct Index {
    key: Option<crate::file_cache::Key>,
    bytes: Arc<Vec<u8>>,
    classes: Arc<HashMap<String, u32>>,
    resources: Arc<std::sync::OnceLock<Result<std::collections::HashSet<String>, Error>>>,
}

static SHARED: Mutex<Vec<Index>> = Mutex::new(Vec::new());

/// How many indexes [`SHARED`] keeps, the latest first: a process uses one JDK, its tests a few at most.
const SHARED_KEPT: usize = 4;

impl JImage {
    /// The Temurin 21.0.13+9 image whose standard provider and all its
    /// encoders are covered by the default-encoder rule. Bind the contents
    /// of the open image, not just its index or the release string.
    pub(crate) fn default_encoder_image(&self) -> bool {
        use crate::file_cache::Key;
        static CHECKED: Mutex<Option<Key>> = Mutex::new(None);
        let mut file = self.file.borrow_mut();
        let Some(key) = Key::of(&file, &self.modules) else { return false };
        if file.metadata().map(|m| m.len()).ok() != Some(142_521_986) { return false; }
        let mut checked = CHECKED.lock().unwrap_or_else(|e| e.into_inner());
        if checked.as_ref() == Some(&key) { return true; }
        if file.rewind().is_err()
            || crate::digest::sha256_reader(&mut *file).ok().as_deref() !=
                Some("a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c")
            || Key::of(&file, &self.modules).as_ref() != Some(&key) { return false; }
        *checked = Some(key);
        true
    }

    /// Bind a bootstrap miss to the complete module index and the implementation of the lookup.
    /// These are Class.class, the JNI library and HotSpot from the exercised Temurin 17.0.10+7
    /// Linux image. The Java wrapper delegates to forName0 on an ordinary launch without a
    /// security manager. Presence in a module alone does not establish which loader defines it.
    pub(crate) fn bootstrap_lookup_index(&self) -> Option<&str> {
        self.bootstrap_lookup.get_or_init(|| {
            let class = self.read_class("java/lang/Class").ok()??;
            if crate::digest::sha256_hex(&class) != "ec0a16aaee9ddf614ee97018ddc9941666817fb6be7e627c4e04df2266419aa7"
                || self.module_of("java/lang/Class").as_deref() != Some("java.base")
                || self.module_of("java/lang/ClassNotFoundException").as_deref() != Some("java.base") {
                return None;
            }
            let lib = self.modules.parent()?;
            for (name, expected) in [
                ("libjava.so", "6f467f06df31b7c5fedb3400187c4f767fe2e3a12d626f11523ce89120803bad"),
                ("server/libjvm.so", "426debe4d1e614a6ff0dab237fcec5a5a1416889437fb867195d71ead2b81ff5"),
            ] {
                if crate::digest::sha256_reader(File::open(lib.join(name)).ok()?).ok()? != expected { return None; }
            }
            Some(crate::digest::sha256_hex(&self.index))
        }).as_deref()
    }

    pub(crate) fn missing_bootstrap_class(&self, binary: &str) -> Option<&str> {
        if !ordinary_binary_name(binary) || self.contains(&binary.replace('.', "/")) { return None; }
        self.bootstrap_lookup_index()
    }

    /// The zone database shipped alongside this particular modules image.
    pub(crate) fn tzdb_sha256(&self) -> Option<String> {
        let bytes = std::fs::read(self.modules.parent()?.join("tzdb.dat")).ok()?;
        Some(crate::digest::sha256_hex(&bytes))
    }

    /// The target VM's native byte order, including when the checker reads another
    /// installation's image. Unknown VM file formats keep native word layout opaque.
    pub(crate) fn hot_spot_big_endian(&self) -> Option<bool> {
        let mut header = [0; 6];
        File::open(self.modules.parent()?.join("server/libjvm.so")).ok()?.read_exact(&mut header).ok()?;
        if &header[..4] != b"\x7fELF" { return None; }
        match header[5] { 1 => Some(false), 2 => Some(true), _ => None }
    }

    /// Opens `<java_home>/lib/modules`: share immutable indexes, keeping a separate resource descriptor for each open.
    pub fn open(java_home: &Path) -> Result<JImage, Error> {
        let path = java_home.join("lib").join("modules");
        JImage::open_file(&path).map_err(|e| Error::new(format!("{}: {e}", path.display())))
    }

    /// Finds a JDK: `$JAVA_HOME`, or the home of the `java` on `$PATH`.
    pub fn find_java_home() -> Option<PathBuf> {
        if let Some(home) = std::env::var_os("JAVA_HOME") {
            let home = PathBuf::from(home);
            if home.join("lib").join("modules").exists() {
                return Some(home);
            }
        }
        let path = std::env::var_os("PATH")?;
        for dir in std::env::split_paths(&path) {
            let java = dir.join("java");
            if java.is_file() {
                let real = std::fs::canonicalize(&java).unwrap_or(java);
                if let Some(home) = real.parent().and_then(Path::parent) {
                    if home.join("lib").join("modules").exists() {
                        return Some(home.to_path_buf());
                    }
                }
            }
        }
        None
    }

    /// Opens the image of the JDK [`find_java_home`](Self::find_java_home) finds, if any.
    pub fn open_default() -> Option<JImage> {
        JImage::open(&JImage::find_java_home()?).ok()
    }

    fn open_file(path: &Path) -> Result<JImage, Error> {
        let mut file = File::open(path).map_err(|e| Error::new(format!("cannot open: {e}")))?;
        let mut header = [0u8; HEADER_SIZE];
        file.read_exact(&mut header).map_err(|_| Error::new("jimage: too short"))?;
        let raw_magic = u32::from_le_bytes([header[0], header[1], header[2], header[3]]);
        let little_endian = if raw_magic == MAGIC {
            true
        } else if raw_magic.swap_bytes() == MAGIC {
            false
        } else {
            return Err(Error::new("jimage: bad magic"));
        };
        let field = |at: usize| {
            let b = [header[at], header[at + 1], header[at + 2], header[at + 3]];
            if little_endian {
                u32::from_le_bytes(b)
            } else {
                u32::from_be_bytes(b)
            }
        };
        // Header: magic, version, flags, resource count, table length, locations size, strings size.
        let table_length = field(16) as usize;
        let locations_size = field(20) as usize;
        let strings_size = field(24) as usize;
        let offsets_start = HEADER_SIZE + table_length * 4;
        let locations_start = offsets_start + table_length * 4;
        let strings_start = locations_start + locations_size;
        let index_size = strings_start + strings_size;
        let key = crate::file_cache::Key::of(&file, path);
        if key.is_some() {
            let shared = SHARED.lock().unwrap_or_else(|e| e.into_inner());
            if let Some(hit) = shared.iter().find(|e| e.key == key && e.bytes.len() == index_size) {
                return Ok(JImage { file: RefCell::new(file), modules: path.to_owned(), index: hit.bytes.clone(),
                    little_endian, locations_start, strings_start, offsets_start, classes: hit.classes.clone(),
                    resources: hit.resources.clone(), bootstrap_lookup: OnceCell::new() });
            }
        }
        if index_size as u64 > file.metadata()?.len() { return Err(Error::new("jimage: index larger than file")); }
        let mut index = vec![0u8; index_size];
        index[..HEADER_SIZE].copy_from_slice(&header);
        file.read_exact(&mut index[HEADER_SIZE..]).map_err(|_| Error::new("jimage: index larger than file"))?;
        if key != crate::file_cache::Key::of(&file, path) { return Err(Error::new("jimage changed during read")); }
        let mut shared = SHARED.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(at) = shared.iter().position(|e| *e.bytes == index) {
            let mut entry = shared.remove(at);
            entry.key = key;
            shared.insert(0, entry.clone());
            let Index { bytes: index, classes, resources, .. } = entry;
            return Ok(JImage { file: RefCell::new(file), modules: path.to_owned(), index, little_endian, locations_start, strings_start, offsets_start, classes, resources, bootstrap_lookup: OnceCell::new() });
        }
        let mut image = JImage { file: RefCell::new(file), modules: path.to_owned(), index: Arc::new(index), little_endian, locations_start, strings_start, offsets_start, classes: Arc::default(), resources: Arc::default(), bootstrap_lookup: OnceCell::new() };
        let mut classes = HashMap::with_capacity(table_length);
        for i in 0..table_length {
            let location = image.location(i as u32)?;
            if image.string(location.extension)? != "class" {
                continue;
            }
            let parent = image.string(location.parent)?.into_owned();
            let base = image.string(location.base)?;
            let name = if parent.is_empty() { base.into_owned() } else { format!("{parent}/{base}") };
            classes.insert(name, i as u32);
        }
        image.classes = Arc::new(classes);
        shared.insert(0, Index { key, bytes: image.index.clone(), classes: image.classes.clone(), resources: image.resources.clone() });
        shared.truncate(SHARED_KEPT);
        Ok(image)
    }

    fn u32_at(&self, at: usize) -> Result<u32, Error> {
        let b = self.index.get(at..at + 4).ok_or_else(|| Error::new("jimage: truncated"))?;
        let bytes = [b[0], b[1], b[2], b[3]];
        Ok(if self.little_endian { u32::from_le_bytes(bytes) } else { u32::from_be_bytes(bytes) })
    }

    fn location(&self, index: u32) -> Result<Location, Error> {
        let offset = self.u32_at(self.offsets_start + index as usize * 4)? as usize;
        let mut pos = self.locations_start + offset;
        let mut loc = Location::default();
        loop {
            let byte = *self.index.get(pos).ok_or_else(|| Error::new("jimage: truncated location"))?;
            pos += 1;
            let kind = byte >> 3;
            if kind == 0 {
                break;
            }
            let length = (byte & 7) as usize + 1;
            let mut value: u64 = 0;
            for _ in 0..length {
                value = (value << 8) | u64::from(*self.index.get(pos).ok_or_else(|| Error::new("jimage: truncated location"))?);
                pos += 1;
            }
            match kind {
                1 => loc.module = value as u32,
                2 => loc.parent = value as u32,
                3 => loc.base = value as u32,
                4 => loc.extension = value as u32,
                5 => loc.offset = value,
                6 => loc.compressed = value,
                7 => loc.uncompressed = value,
                _ => return Err(Error::new(format!("jimage: unknown location attribute {kind}"))),
            }
        }
        Ok(loc)
    }

    /// A string of the table. They are modified UTF-8 (as in class files); the ones that matter here, module and
    /// class names, are ASCII, and anything else is decoded leniently.
    fn string(&self, offset: u32) -> Result<std::borrow::Cow<'_, str>, Error> {
        let start = self.strings_start + offset as usize;
        let rest = self.index.get(start..).ok_or_else(|| Error::new("jimage: bad string offset"))?;
        let end = rest.iter().position(|&b| b == 0).ok_or_else(|| Error::new("jimage: unterminated string"))?;
        Ok(match std::str::from_utf8(&rest[..end]) {
            Ok(s) => std::borrow::Cow::Borrowed(s),
            Err(_) => std::borrow::Cow::Owned(crate::classfile::decode_modified_utf8(&rest[..end])),
        })
    }

    /// The module a class lives in, such as `java.base`.
    pub fn module_of(&self, class_name: &str) -> Option<String> {
        let index = *self.classes.get(class_name)?;
        let location = self.location(index).ok()?;
        self.string(location.module).ok().map(|s| s.into_owned())
    }

    pub fn contains(&self, class_name: &str) -> bool {
        self.classes.contains_key(class_name)
    }

    /// Class loaders consult modules before the application paths. Check every module
    /// for the particular resource, including modules other than java.base.
    pub(crate) fn contains_resource(&self, name: &str) -> Result<bool, Error> {
        let names = self.resources.get_or_init(|| {
            let mut names = std::collections::HashSet::new();
            for index in 0..(self.locations_start - self.offsets_start) / 4 {
                let loc = self.location(index as u32)?;
                let parent = self.string(loc.parent)?;
                let mut name = if parent.is_empty() { String::new() } else { format!("{parent}/") };
                name.push_str(&self.string(loc.base)?);
                let ext = self.string(loc.extension)?;
                if !ext.is_empty() { name.push('.'); name.push_str(&ext); }
                names.insert(name);
            }
            Ok(names)
        }).as_ref().map_err(Clone::clone)?;
        Ok(names.contains(name))
    }

    /// Class names in this image, without a .class suffix.
    pub fn class_names(&self) -> impl Iterator<Item = &str> {
        self.classes.keys().map(String::as_str)
    }

    fn read_resource(&self, offset: u64, length: usize) -> Result<Vec<u8>, Error> {
        let mut file = self.file.borrow_mut();
        file.seek(SeekFrom::Start(self.index.len() as u64 + offset)).map_err(|e| Error::new(format!("jimage: seek failed: {e}")))?;
        let mut bytes = vec![0u8; length];
        file.read_exact(&mut bytes).map_err(|_| Error::new("jimage: truncated resource"))?;
        Ok(bytes)
    }

    /// The bytes of a class file, by internal name (`java/lang/Math`).
    pub fn read_class(&self, class_name: &str) -> Result<Option<Vec<u8>>, Error> {
        let Some(&index) = self.classes.get(class_name) else {
            return Ok(None);
        };
        let location = self.location(index)?;
        if location.compressed == 0 {
            return Ok(Some(self.read_resource(location.offset, location.uncompressed as usize)?));
        }
        let mut bytes = self.read_resource(location.offset, location.compressed as usize)?;
        // Compression headers may be stacked; each is 29 bytes: magic, compressed size, uncompressed size,
        // decompressor name offset, decompressor config offset, is_terminal.
        loop {
            if bytes.len() < 29 || self.header_u32(&bytes, 0) != 0xCAFE_FAFA {
                return Ok(Some(bytes));
            }
            let compressed = self.header_u64(&bytes, 4) as usize;
            let decompressor = self.header_u32(&bytes, 20);
            let name = self.string(decompressor)?.into_owned();
            if name != "zip" {
                return Err(Error::new(format!("jimage: {class_name} is compressed with {name:?}, which is not supported")));
            }
            let payload = bytes.get(29..29 + compressed).ok_or_else(|| Error::new("jimage: truncated compressed resource"))?;
            let mut out = Vec::new();
            flate2::read::ZlibDecoder::new(payload).read_to_end(&mut out).map_err(|e| Error::new(format!("jimage: inflate failed: {e}")))?;
            bytes = out;
        }
    }

    fn header_u32(&self, bytes: &[u8], at: usize) -> u32 {
        let b = [bytes[at], bytes[at + 1], bytes[at + 2], bytes[at + 3]];
        if self.little_endian { u32::from_le_bytes(b) } else { u32::from_be_bytes(b) }
    }

    fn header_u64(&self, bytes: &[u8], at: usize) -> u64 {
        let mut b = [0u8; 8];
        b.copy_from_slice(&bytes[at..at + 8]);
        if self.little_endian { u64::from_le_bytes(b) } else { u64::from_be_bytes(b) }
    }

    /// The hash the image's perfect hash tables use, exposed for tests of the format.
    pub fn hash(name: &str, seed: i32) -> i32 {
        let mut hash = seed;
        for &byte in name.as_bytes() {
            hash = hash.wrapping_mul(HASH_MULTIPLIER) ^ i32::from(byte);
        }
        hash & 0x7FFF_FFFF
    }
}

// A conservative subset of ordinary, fully qualified top-level binary names.
fn ordinary_binary_name(name: &str) -> bool {
    name.contains('.') && name.split('.').all(|part| {
        let mut bytes = part.bytes();
        bytes.next().is_some_and(|b| b.is_ascii_alphabetic() || b == b'_')
            && bytes.all(|b| b.is_ascii_alphanumeric() || b == b'_')
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bootstrap_misses_require_an_ordinary_qualified_name() {
        for name in ["example.Missing", "sun.misc.SharedSecrets", "p._Type2"] {
            assert!(ordinary_binary_name(name));
        }
        for name in ["", "int", "V", "[Ljava.lang.String;", "p/C", "p..T", "p.", ".T", "p.9T", "p.T$1", "p.T\0"] {
            assert!(!ordinary_binary_name(name));
        }
    }

    #[test]
    fn reads_classes_from_the_local_jdk() {
        crate::tool_tier!();
        let Some(home) = JImage::find_java_home() else {
            eprintln!("no JDK found; skipping");
            return;
        };
        let image = JImage::open(&home).expect("the JDK image opens");
        assert_eq!(image.module_of("java/lang/Object").as_deref(), Some("java.base"));
        let bytes = image.read_class("java/lang/Math").unwrap().expect("java.lang.Math");
        let class = crate::classfile::ClassFile::parse(&bytes).unwrap();
        assert_eq!(class.name, "java/lang/Math");
        assert!(class.methods.iter().any(|m| m.name == "multiplyExact"));
        assert!(image.read_class("no/such/Class").unwrap().is_none());
        assert!(image.contains("java/util/List"));
    }

    /// The image's header and index, as a file of their own: an image with no resources, which opens like the real
    /// one (opening reads the index only).
    fn index_copy(home: &Path, dir: &Path, edit: impl FnOnce(&JImage, &mut Vec<u8>)) -> PathBuf {
        let real = JImage::open(home).unwrap();
        let mut bytes = real.index.to_vec();
        edit(&real, &mut bytes);
        let _ = std::fs::remove_dir_all(dir);
        std::fs::create_dir_all(dir.join("lib")).unwrap();
        std::fs::write(dir.join("lib").join("modules"), &bytes).unwrap();
        dir.to_path_buf()
    }

    #[test]
    fn images_opened_on_the_same_index_share_its_classes_and_another_index_gets_its_own() {
        crate::tool_tier!();
        let Some(home) = JImage::find_java_home() else {
            eprintln!("no JDK found; skipping");
            return;
        };
        let first = JImage::open(&home).unwrap();
        let second = JImage::open(&home).unwrap();
        assert!(Arc::ptr_eq(&first.classes, &second.classes), "a second open of one image builds its classes again");
        assert!(Arc::ptr_eq(&first.index, &second.index));
        assert_eq!(first.read_class("java/lang/Math").unwrap(), second.read_class("java/lang/Math").unwrap());

        // Keyed by the index's bytes, not by the path: the same index elsewhere shares, and one byte changed doesn't.
        let tmp = std::env::temp_dir().join(format!("jimage-shared-{}", std::process::id()));
        let same = JImage::open(&index_copy(&home, &tmp.join("same"), |_, _| {})).unwrap();
        assert!(Arc::ptr_eq(&first.classes, &same.classes));
        let renamed = index_copy(&home, &tmp.join("renamed"), |real, bytes| {
            let location = real.location(real.classes["java/lang/Object"]).unwrap();
            let at = real.strings_start + location.base as usize;
            assert_eq!(&bytes[at..at + 7], b"Object\0");
            bytes[at] = b'X';
        });
        let other = JImage::open(&renamed).unwrap();
        assert!(!Arc::ptr_eq(&first.classes, &other.classes));
        assert!(other.contains("java/lang/Xbject") && !other.contains("java/lang/Object"));
        assert!(first.contains("java/lang/Object") && !first.contains("java/lang/Xbject"));
        assert!(JImage::open(&home).unwrap().contains("java/lang/Object"), "the other index replaced the shared one");
        let _ = std::fs::remove_dir_all(&tmp);
    }
}
