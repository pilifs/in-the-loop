## What I set out to do, the approach I took, and what worked

X4, Resilience4j #2506 (provisional, written before the first job returned; the leg's last commit replaces it).
Caller histories on both original bulkhead archives and X4.6 given to the frozen library as it is. Where things
stand: `evidence-notes.md`.

## Major snags

- **The frozen plan named a numbered target nobody wrote** (`route.kind: numbered-target`, `target/`). Revision 1
  routes the case as a public comparison, like the round's other cases. 20 minutes. Search `numbered-target`.

## What to reuse

- `public/caller/GatedHandoff.java`: actors of a second JVM scheduled at method-entry gates, with a hook method for
  every other stop.

## What I would tell the next fork, and open questions

- See the last commit of this case.
