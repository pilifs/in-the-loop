"""Issue a fresh contestant directory from the original offline pilot kit."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
from pathlib import Path
import re
import shutil
from zipfile import ZipFile

KIT = "de4a517b4179508d06be214633a541dcc66e3a76f876a218220e4627b87527df"
PACKET = ("README.md", "SOURCES.md", "SHA256SUMS", "counts.json", "data.sqlite", "query.py",
          "references/brown-pelican-dock.jpg", "references/brown-pelicans-flight.jpg")
FIELDS = ("vehicle", "cost_cap", "rate_card", "deadline", "tool_manifest", "submission_contract")


def assignment(template, fields):
    _, card, _ = template.split("\n---\n")
    if set(fields) != set(FIELDS) or any(not v.strip() or not v.isprintable() or "{" in v or "}" in v
                                         for v in fields.values()):
        raise ValueError("give each field one complete line")
    text = re.sub(r"{{(\w+)}}", lambda m: fields[m[1]], card)
    if "{{" in text or "}}" in text:
        raise ValueError("unfilled assignment")
    return (text.strip() + "\n").encode()


def issue(kit, directory, fields):
    if directory.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("keep contestant materials outside the checkout")
    with kit.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != KIT:
            raise ValueError("expected the original Pilot 0.1 ZIP")
        stream.seek(0)
        with ZipFile(stream) as archive:
            card = assignment(archive.read("organizer/round.md").decode(), fields)
            directory.mkdir(mode=0o700)
            try:
                packet = directory / "packet"
                (packet / "references").mkdir(parents=True)
                for name in PACKET:
                    with archive.open("packet/" + name) as src, (packet / name).open("xb") as dst:
                        shutil.copyfileobj(src, dst)
                sums = (packet / "SHA256SUMS").read_bytes()
                expected = {name: digest for digest, name in (line.split("  ") for line in sums.decode().splitlines())}
                if expected.keys() != set(PACKET) - {"SHA256SUMS"}:
                    raise ValueError("unexpected packet inventory")
                for name, digest in expected.items():
                    with (packet / name).open("rb") as src:
                        if file_digest(src, "sha256").hexdigest() != digest:
                            raise ValueError(f"packet mismatch in {name}")
                (directory / "assignment.md").write_bytes(card)
            except BaseException:
                shutil.rmtree(directory)
                raise
    return {"assignment": sha256(card).hexdigest(), "packet": sha256(sums).hexdigest(),
            "database": expected["data.sqlite"]}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("directory", type=Path)
    for key in FIELDS:
        parser.add_argument("--" + key.replace("_", "-"), required=True)
    args = parser.parse_args()
    try:
        pins = issue(args.kit, args.directory, {k: getattr(args, k) for k in FIELDS})
    except (ValueError, OSError) as error:
        parser.error(str(error))
    for name, digest in pins.items():
        print(name, digest)
