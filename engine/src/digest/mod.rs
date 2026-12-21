mod sha256;
pub(crate) use sha256::hex;
pub use sha256::{sha256, sha256_hex};

#[cfg(feature = "series")]
mod incremental;
#[cfg(feature = "series")]
pub(crate) use incremental::Sha256;
