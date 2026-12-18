# Should we trim debate history before a rewrite?

The live schedule uses seed 315879, ten rooms of 95 workers each and 100 initial
manuscripts per room. Each story has a returning author, challenger and defender.
They share an ordered thread of drafts and arguments, including reasons. Other
stories have separate threads. Five authors in each room take on two stories.
Every invocation starts afresh and sees only its explicit inputs.

## Comparison

This measurement plan was written during the first round, before inspecting any
manuscript counts or votes. Each story gets three second edits in shuffled order.
Full and Repeat see the first draft, objection, reply, first edit, new objection
and new reply. Short sees the last three only. All receive the same task with
their assigned echo word. Count nonempty segments separated by literal bars.
An empty segment invalidates the format. A pass needs twelve segments and the
case-folded whole word in the first and last segments only. Report directions
within stories against the identical-prompt control, separately by author model.
An edit that repeats its first draft's error and an edit that loses a pass lead
to different investigations.

Track resurfacing word pairs as a second, exploratory check. From the first
objection and reply, take adjacent word pairs in either choice or reason absent
from both the initial story and the three messages visible in Short. Count distinct
pairs reappearing in each second manuscript, including the one with no direct
route. Count a pair only within the same field. This can pick up coincidences
and miss paraphrase or a changed condition. It cannot measure influence.

A fourth worker chooses among all three stories in random order, without author,
argument, rationale, check or branch label. Keep all three. Compare chosen
positions and checks, including misses with a passing alternative. One editor
then picks from ten such choices in the room. Keep unsuccessful stories too.
A malformed vote defaults to Full on the first ballot or the first option on
subsequent selections, and stays unknown in the record.

## Deeper readings

Each of the 100 worker finalists gets two further rounds. A worker may request
round five and then six. The round-three vote supplies feedback, rounds four
and five control continuation and six is the cap. No vote can summon a supervisor
early. Each supervisor questions an author, challenger or defender, reads the
answer and records a judgment before choosing a finalist. An unknown question
recipient routes to the author. Heads choose again and challenge one another.
Two executives separately recommend from the same shortlist.

Retain questions, contrary readings, rejections and gaps. Match retries to the
actual prompt version. Check the repeat against the first prepared prompt on
both paths. Timing, caching and provider state may differ. The anonymous choices
address reader appeal as judged by workers. No caregiver preference, approved
decision or finished illustrated book is observed.
