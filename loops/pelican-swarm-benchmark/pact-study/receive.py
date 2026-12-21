"""Answer saved Pact questions on a single file-backed inventory."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from review import questions
from itl_inference import Ledger, decode, encode, pin, require
from quick import INDEX, read

PAGE = "6e47da46b2accd7350605911043c59b7c9bda49251fb9ef9f4356bf44c7001b9"

def inputs(paths):
    for path in paths:
        with path.open("rb") as f:
            yield f.read(32769)


def answer(folder,paths):
    # Check both files before trusting even the page's story and turn mapping.
    revision = decode(read("selection.json",INDEX))["revision"]
    raw = (folder/"pact.html").read_bytes()
    require(pin(raw)==PAGE,"different Pact page")
    data = decode(raw.split(b'id="data">',1)[1].split(b"</script>",1)[0])
    del raw
    require(data["pact"]==revision,"different page revision")
    with (folder/"history.jsonl").open("rb") as stream, Ledger.spool(
            stream,expected=revision,directory=folder) as h:
        yield from questions.answers(h,data,inputs(paths))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="directory containing pact.html and history.jsonl")
    parser.add_argument("questions",type=Path,nargs="+",help="one or more question files in order")
    args = parser.parse_args()
    for result in answer(args.folder,args.questions):
        sys.stdout.buffer.write(encode(result)+b"\n")
