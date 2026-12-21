# Do the same dependencies still have matching requests?

Start with this folder as `.itl` in a disposable Git project. There are no
adopted questions. The [sample](projects/npm/fixtures/requests.jsonl)
comes from a [public npm lock](../../../llm-dlc/infra/cdn/package-lock.json).
It names 94 dependencies requested by one or more packages. Each requesting
package path is an origin. The plan counts every requested name, even if
there is no installed entry for it.

## Ask privately

From the full checkout with `itl` on PATH and Python 3.11 or newer, run

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/requests.XXXXXXXX")
git init -q "$work/repo"
cp -R .itl/examples/requests "$work/repo/.itl"
mkdir "$work/repo/service"
cd "$work/repo/service"
itl questions list
itl questions fields --project npm
itl questions fields --project npm --support regular-optional
itl questions fields --project npm --support regular-optional \
  --agreement 2 --draft requests narrow
itl ask npm/requests --draft narrow --case workerd --save narrow
```

The first question asks for two paths requesting identical version text
with no contradiction. Both `miniflare` and `wrangler` request
`1.20261006.1` for `workerd`. The answer covers thirteen names.
Four names occur only in other request tables and stay explicitly excluded.

## Does a peer constraint count?

```sh
itl questions fields --project npm --support declared --agreement 2 --draft requests broad
itl ask npm/requests --draft broad --case unenv --save broad
itl questions compare narrow broad
itl questions compare narrow broad --case workerd
itl questions diff npm/requests broad --check unenv --check workerd > "$work/proposed.patch"
```

Including peer and development requests still gives thirteen names.
The peer entry under `node_modules/@cloudflare/unenv-preset` asks for
`>1.20260305.0 <2.0.0-0` for `workerd`. That text differs from
both ordinary requests. The same requester asks for `2.0.0-rc.24` for
`unenv`, agreeing with `wrangler`. So `unenv` takes the place of
`workerd`. The four excluded names now have one origin each.

A team assembling a table of literal requests may want the stricter
check. A team deciding which versions to install needs a resolver.
A different string alone cannot establish incompatibility. Distinct
requesters also need not be independent authors.

## What would we miss without that requester?

```sh
itl ask npm/requests --draft broad --without-origin node_modules/@cloudflare/unenv-preset --save hidden
itl questions compare broad hidden --case workerd
itl questions compare broad hidden --case unenv
itl questions compare narrow hidden --cross --case workerd
itl questions recovery hidden --case workerd
itl questions verify broad --show
```

Removing those two peer requests from the calculation hides a conflict
and costs an agreement. It leaves the narrow reading untouched. The
recovery check looks at the intact values again and warns about the
hidden conflict. The original answer still replays.

## Which request matters now?

Test one further loss at a time in both saved answers.

```sh
item=request/node_modules/miniflare/dependencies/workerd
itl questions compare broad hidden --id "$item"
itl questions impact hidden --id "$item"
itl questions compare broad hidden --withdraw-each
```

With the peer entry, losing the request from `miniflare` leaves a
conflict. Without the peer, losing that same request costs the answer.
Only `wrangler` still supplies a value.

In both views 26 single losses cost at least one answer. Of the
107 request and dependency pairs tested in both, three change their
effect. Both ordinary requests for `workerd` now matter. Losing the
`wrangler` request for `unenv` no longer costs an answer because there
is already too little support. The two peer requests can only be
tested in the intact view. Losing one of those hid the conflict.

## Review the useful part

Compare your proposed patch with [declared.patch](declared.patch).
The example keeps the reader's rule and adds what a requesting path
means, one agreement and one disagreement. After reviewing it, try
the patch in this disposable copy.

```sh
cd "$work/repo"
git apply --check .itl/declared.patch
git apply .itl/declared.patch
itl questions check npm/requests
itl ask npm/requests --save adopted
itl questions compare broad adopted
itl questions verify narrow
```

The descriptions differ and all 94 readings agree. A recipient needs
the manifest, approved sample, reviewed declaration and check file.
Neither private draft is part of the patch. To test the narrower rule
against the same two examples, run `itl questions check npm/requests --draft narrow`.
Expect exit 1. Both cases fail even though thirteen names still qualify.
Run the check without the draft to see both pass again.

## Keep an alternative after the project moves on

Should we recover the peer request for `workerd`? It depends on whether
we need matching text or a complete list. Start with `hidden` from above
in the disposable copy. Move the old sample out of the project to
simulate an archived inventory. Then draft the alternative.

```sh
cd "$work/repo"
archive="$work/archive.jsonl"
mv .itl/projects/npm/fixtures/requests.jsonl "$archive"
cd service
itl questions private
itl questions recovery hidden --inventory "$archive" --restore-each
itl questions fields --answer hidden --inventory "$archive" --support declared --complete --draft npm/lists trial
itl questions challenge hidden --inventory "$archive" --draft npm/lists trial --case workerd --save complete
itl questions verify complete --inventory "$archive"
item=request/node_modules/@cloudflare/unenv-preset/peerDependencies/workerd
itl questions recovery hidden --inventory "$archive" --id "$item"
itl questions recovery complete --inventory "$archive" --id "$item"
itl questions compare hidden complete --left-inventory "$archive" --right-inventory "$archive" --case unenv
mv "$archive" ../.itl/projects/npm/fixtures/requests.jsonl
itl questions verify hidden
itl questions verify complete
```

The alternative still withholds the same two peer requests. Both
`miniflare` and `wrangler` request `1.20261006.1` for `workerd`. Restoring
the peer adds `>1.20260305.0 <2.0.0-0`. The list becomes complete and
the agreement disappears. Restoring the other peer completes the
`unenv` list and restores agreement. The focused save retains all 94
cases. Each answer replays independently. No binding or resolver is needed.

## Check the source separately

Return to the full trusted source checkout for this check. It runs the
[projector](project.py) explicitly using exported modules, checks the
result byte for byte and invokes a [second reader](check.py). That
reader checks each cited pointer, selected ID, value, origin and case
against the pinned lock. It exercises both groups, the withdrawal,
restoration, replay and the adopted declaration without installing packages.

```sh
modules=$(mktemp -d "$HOME/.cache/requests-check.XXXXXXXX")
itl python --inference "$modules"
itl python --support "$modules"
python3 -I -S -B .itl/examples/requests/project.py "$modules" "$modules/requests.jsonl"
cmp "$modules/requests.jsonl" .itl/examples/requests/projects/npm/fixtures/requests.jsonl
python3 -I -S -B .itl/examples/requests/check.py "$(command -v itl)"
```
