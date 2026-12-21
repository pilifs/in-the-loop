# Which row should a time-zone picker recover first?

A menu groups locations by the first part of a zone name. For each
country code, suggest a section if at least one row is visible and all
visible rows agree. Suppose the Asia section goes offline. Would
recovering one row help several codes? Could it also overturn a suggestion?

## Try the proposed question

Start in a trusted checkout with Git, Python 3.11+ and `itl` on PATH.
The [projector](project.py) reads two public-domain files from tzdb
2026e included here. [iso3166.tab](sources/iso3166.tab) supplies the
249 codes. Each of the 312 rows in [zone1970.tab](sources/zone1970.tab)
belongs to **every** code in its first column. The case plan survives the
simulated outage. Row numbers are specific to these pinned tables.

Review [section.patch](section.patch) before applying it to a disposable
project. It adds a single declaration. Each checkout binds its own
inventory matching the [manifest](project.toml).

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/picker.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
itl python --support "$work/modules"
python3 -I -S -B .itl/examples/zones/project.py "$work/modules" "$work/zones.jsonl"
git init -q "$work/repo"
mkdir "$work/repo/.itl" "$work/repo/service"
cp .itl/examples/zones/project.toml "$work/repo/.itl/"
cp .itl/examples/zones/section.patch .itl/examples/zones/lists.patch "$work/"
cd "$work/repo/service"
git -C .. apply --check "$work/section.patch"
git -C .. apply "$work/section.patch"
itl questions list
itl questions bind picker "$work/zones.jsonl"
itl ask picker/section --save intact
itl ask picker/section --without-origin Asia --save offline
itl questions recovery offline --restore-each
itl questions recovery offline --id row/40
```

Every trial starts with the same 74 rows withheld. Recovery explicitly
reads the original rows. It changes no records. The most suggestions
return with [Asia/Bangkok](sources/zone1970.tab#L305), five including VN.
The second VN entry is still missing. With both visible, they agree.

[Asia/Dubai](sources/zone1970.tab#L40) restores four suggestions for
AE, OM, RE and SC. For TF it contradicts the visible
[Indian/Maldives](sources/zone1970.tab#L218) entry. The offline
suggestion of Indian was possible only because the conflict was hidden.

## Which section matters most?

Suppose any one section can go offline. Start from the saved intact
answer. Try losing the two rows for CD separately, then together.

```sh
itl questions impact intact --by-origin
itl questions impact intact --case CD
itl questions impact intact --by-origin --case CD
itl questions impact intact --by-origin --case CL
```

Losing Africa costs the most suggestions, 55. CD uses
[Maputo](sources/zone1970.tab#L232) and [Lagos](sources/zone1970.tab#L236).
Either alone still gives Africa. Losing both costs the suggestion.

America and Pacific tie for the most apparent gains, three each.
For [Chile](sources/zone1970.tab#L126) the gains point in opposite
directions. Hiding America leaves only Pacific/Easter. Hiding
Pacific/Easter leaves three America rows. With all four visible,
there is no single section to suggest.

## Change the standard

```sh
itl questions fields --answer offline --support locations
itl questions fields --answer offline --support locations --complete --draft picker/complete trial
itl questions challenge offline --draft picker/complete trial --case TF --save lists
itl questions recovery lists --restore-each
itl questions recovery lists --id row/305
itl questions compare offline lists --case TF
itl questions diff picker/complete trial
```

The plan has 312 distinct rows. The profile reports eight visible
sections with 238 rows between them. It counts the 74 withheld rows
separately. Completeness asks whether every planned row is present. Dubai now
restores five lists, including TF. Bangkok restores four. VN still
needs [Asia/Ho_Chi_Minh](sources/zone1970.tab#L348).

A reader with an earlier answer and its inventory proposed
[this declaration](lists.patch). The private save keeps all 74
withdrawals. The patch keeps only the question and its assumptions.
Review it, then test it beside the original in the disposable checkout.

```sh
git -C .. apply --check "$work/lists.patch"
git -C .. apply "$work/lists.patch"
itl ask picker/lists --without-origin Asia --save adopted
itl questions compare lists adopted
itl questions verify offline
```

The titles differ. All 249 case readings match. Each new checkout
needs the pinned inventory and its own binding.
If a complete list **and** agreement are necessary, try a private
policy on the same inventory. Neither record restores more than four.

```sh
python3 -I -S -B - "$work" <<'PY'
import json, sys, tomllib
from pathlib import Path
work = Path(sys.argv[1])
sys.path.insert(0, str(work / "modules"))
from itl_inference import Ledger
from itl_support import Study, decide

root = work / "repo/.itl"
project = tomllib.loads((root / "project.toml").read_text())["projects"]["picker"]
spec = json.loads((root / "projects/picker/questions/section.json").read_bytes())
with (work / "zones.jsonl").open("rb") as stream:
    study = Study(Ledger.read(stream, expected=project["sha256"]), spec)

def both(rule, visible, gaps):
    return decide({"type": "all"} if gaps else rule, visible, gaps)

for policy in (None, both):
    result = study.restorations(without_origin=["Asia"], policy=policy)
    print(result["calculation"], result["summary"])
PY
```

## Hide another section

```sh
itl ask picker/section --without-origin Asia --without-origin Indian --save two
itl questions recovery two --id row/40
itl questions verify offline
itl questions verify intact
```

Dubai alone now makes TF look settled on Asia. That gain is provisional.
The intact table still disagrees. These labels only group menu entries.
They cannot establish a user's location, UTC offset or preferred zone.

Return to the trusted source checkout and run
`python3 -I -S -B .itl/examples/zones/check.py "$(command -v itl)"`.
The [check](check.py) rebuilds the inventory and uses a separate reader
of the two tables to check each trial under all three rules. It also
tries losing America and keeps BV and HM on the roster with no observations.
