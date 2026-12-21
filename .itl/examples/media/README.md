# Which suffixes have an uncontested media type?

An index editor wants a label that both registries list, with no
other spelling in either registry. Start with the same six extensions
in two samples. The second adds Python's `common_types` declarations.
If the total stays at two, which labels can the index still use?

## Try it offline

Use the installed `itl`, Git and Python 3.11+. Start at the repository
root. The disposable copy contains the [manifest](project.toml),
[two small samples](projects/labels/fixtures) and a
[reader's proposal](consensus.patch). Review the patch, including
the three expected readings. It applies at the **Git root** even
when you are working in a service directory.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/media.XXXXXXXX")
git init -q "$work/repo"
cp -R .itl/examples/media "$work/repo/.itl"
mkdir "$work/repo/service"
cd "$work/repo/service"
root=$(git rev-parse --show-toplevel)
git -C "$root" apply --check .itl/consensus.patch
git -C "$root" apply .itl/consensus.patch
itl questions check labels/consensus
itl ask labels/consensus --input standard --save before
itl ask labels/consensus --save after
itl questions compare before after --upstream
itl questions compare before after --case .rtf --upstream
```

Both samples support two labels. Only `.txt` stays supported.

| Suffix | What changed in the extended sample |
| --- | --- |
| `.apk` | Python's added declaration agrees with `mime.types` line 664. |
| `.jpg` | Line 2038 and `types_map` agree on `image/jpeg`. The extra spelling `image/jpg` blocks agreement. |
| `.mid` | A lone `audio/sp-midi` on line 1882 now conflicts with `audio/midi`. |
| `.midi` | The empty plan gains one declaration. Two origins are still required. |
| `.rtf` | Line 425 says `application/rtf` and `types_map` says `text/rtf`. Now `common_types` also says `application/rtf`. |

For `.rtf`, the two registries already disagreed. There is now
also a disagreement **within** Python. Counting declarations as
votes would give two for `application/rtf`. The editor chose an
agreement question. Each registry counts once and every visible
contradiction matters. Try requiring only one registry.

```sh
itl questions fields --answer before --support labels --agreement 1 --draft labels/one trial
itl questions challenge before --draft labels/one trial --save single
itl questions compare before single --case .apk
itl questions verify before --case .jpg
```

That change settles `.apk` on the earlier evidence. It cannot settle
the dispute about `.rtf`. The private proposal and answers stay local.

## Ask about shared spellings instead

A different editor wants to find a unique label listed by both
registries, even if one also lists alternatives. Inspect the
[Python policy](shared.py) before running it. It uses the same
checked inventory and the same case plans. A custom calculation
does not become a replayable catalog answer.

```sh
mkdir "$work/modules"
itl python --inference "$work/modules"
itl python --support "$work/modules"
python3 -I -S -B "$root/.itl/shared.py" "$root/.itl" "$work/modules" default \
  "$root/.itl/projects/labels/fixtures/sample-extended.jsonl"
```

This recovers `image/jpeg` for `.jpg` and `application/rtf` for
`.rtf`. Both alternatives are still on record. This comparison
checks exact text. No file was examined and the calculation cannot
establish which label an application will choose.

## Check the original tables

The [projector](project.py) checks the public Debian `media-types`
table and Python's uninitialized `mimetypes` tables against their pins.
This run used `media-types` 14.0.0build1 and CPython 3.14.4. The six
selected examples above work without those versions. For the
full study, use matching sources or keep different versions in a
separate study. Neither view represents a historical software upgrade.

```sh
python3 -I -S -B "$root/.itl/check.py" "$(command -v itl)" /etc/mime.types
python3 -I -S -B "$root/.itl/project.py" "$work/modules" /etc/mime.types "$work"
itl questions bind labels "$work/standard.jsonl" --input full-standard
itl questions bind labels "$work/extended.jsonl" --input full
itl ask labels/consensus --input full-standard --save core
itl ask labels/consensus --input full --save extended
itl questions compare core extended --upstream
```

The roster contains all 205 distinct suffixes in the two Python
tables. The extended view adds nine declarations. Each view gives
135 uncontested labels, 134 in common. The [source check](check.py)
reads the original type lists by suffix, checks every citation and
decision against the installed product and checks the alternative
against the set of registries offering each spelling. It also
rebuilds both small samples byte for byte.
