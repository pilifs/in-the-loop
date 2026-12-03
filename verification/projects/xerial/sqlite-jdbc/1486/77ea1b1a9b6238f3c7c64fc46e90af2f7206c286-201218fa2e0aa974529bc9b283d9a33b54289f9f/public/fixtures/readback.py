"""Read a committed database after the JDBC writer has closed it."""
import sqlite3
import sys
from pathlib import Path

uri = Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
with sqlite3.connect(uri, uri=True) as db:
    rows = db.execute("select id, v is null, typeof(v), length(v), hex(v) from sample order by id")
    print(",".join(":".join("NULL" if value is None else str(value) for value in row) for row in rows))
print(sqlite3.sqlite_version)
