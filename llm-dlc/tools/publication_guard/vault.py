"""Private renderer's cryptographic boundary. No keys in the writer ledger or public packages."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile

from commit_writer import WriterError
from writer_ledger import encoded


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(outputs):
    return {name: digest(data) for name, data in sorted(outputs.items())}


def verify(public_key, body, signature):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), encoded(body).encode()
        )
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise WriterError("invalid disclosure authorization") from exc


class Renderer:
    """Ephemeral custody for isolated rehearsals. No production key loader."""

    def __init__(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        self._wrap = AESGCM(AESGCM.generate_key(bit_length=256))
        self._signing = Ed25519PrivateKey.generate()
        self.verifier = self._signing.public_key().public_bytes_raw().hex()

    def sign(self, body):
        return self._signing.sign(encoded(body).encode()).hex()

    def seal(self, folder: Path, unit: str, outputs: dict[str, bytes]):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        data_key = AESGCM.generate_key(bit_length=256)
        plain = encoded({p: base64.b64encode(b).decode() for p, b in outputs.items()}).encode()
        wrap, nonce = os.urandom(12), os.urandom(12)
        aad = ("itl-evidence/1/" + unit).encode()
        header = wrap + self._wrap.encrypt(wrap, data_key, aad) + nonce
        # Install without replacing an existing package, including on concurrent redelivery.
        with tempfile.NamedTemporaryFile(dir=folder) as f:
            f.write(header + AESGCM(data_key).encrypt(nonce, plain, aad + header))
            f.flush()
            os.fsync(f.fileno())
            try:
                os.link(f.name, folder / unit)
            except FileExistsError:
                if self.open(folder, unit) != outputs:
                    raise WriterError("sealed bytes disagree with the original package")
            fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    def open(self, folder, unit):
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        aad = ("itl-evidence/1/" + unit).encode()
        try:
            data = (folder / unit).read_bytes()
            data_key = self._wrap.decrypt(data[:12], data[12:60], aad)
            doc = AESGCM(data_key).decrypt(data[60:72], data[72:], aad + data[:72])
            return {p: base64.b64decode(b, validate=True) for p, b in json.loads(doc).items()}
        except (InvalidTag, ValueError, OSError) as exc:
            raise WriterError("missing or damaged sealed evidence") from exc
