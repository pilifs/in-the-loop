# Shared Python helpers

## Interface and dependencies

Factory's base area owns the helpers. Use the exports of the named module and check its visibility with `change explain`.
For example, [headings.py](headings.py) reads Markdown text in memory with the Python standard library.
`from build.libs.headings import section` gives you `section("## Goal\nRead offline", "Goal")` → `"Read offline"`.
It returns `None` for an absent or empty section. See [Headings in test_base.py](../../factory/test_base.py).
Keep private helpers inside their area. Adding an ordinary function needs no provider declaration.
