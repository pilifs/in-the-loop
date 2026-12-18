"""Answer saved Witness questions on a single file-backed inventory."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from review import questions
from itl_inference import Ledger, decode, encode, pin, require
from quick import INDEX, read

PAGE = "6b6478a2c656d4918def660496da57f3965d40b415e23f3e5953b14235eb6d67"


def inputs(paths):
    for path in paths:
        with path.open("rb") as f:
            yield f.read(32769)


def answer(folder,paths):
    # Check both files before trusting even the page's story and turn mapping.
    revision = decode(read("selection.json",INDEX))["revision"]
    raw = (folder/"witness.html").read_bytes()
    require(pin(raw)==PAGE,"different Witness page")
    data = decode(raw.split(b'id="data">',1)[1].split(b"</script>",1)[0])
    del raw
    require(data["witness"]==revision,"different page revision")
    with (folder/"history.jsonl").open("rb") as stream, Ledger.spool(
            stream,expected=revision,directory=folder) as h:
        yield from questions.answers(h,data,inputs(paths))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="directory containing witness.html and history.jsonl")
    parser.add_argument("questions",type=Path,nargs="+",help="one or more question files in order")
    args = parser.parse_args()
    for result in answer(args.folder,args.questions):
        sys.stdout.buffer.write(encode(result)+b"\n")
