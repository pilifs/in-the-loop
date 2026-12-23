"""Read recorded JSON inputs from one committed tree, even while the checkout changes."""
from itertools import groupby
import json

import git_objects


class Tree:
    def __init__(self, root, *folders):
        self.root, self.files = root, {}
        listing = git_objects.git(root, "--no-replace-objects", "ls-tree", "-rz", "HEAD", "--", *folders)
        listing.check_returncode()
        for row in filter(None, listing.stdout.split(b"\0")):
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if mode in (b"100644", b"100755") and kind == b"blob":
                self.files[path.decode()] = oid.decode()

    def read(self, paths):
        """Yield only the requested objects, in order. Keep large receipts out of memory between records."""
        objects = [(self.files[path], None) for path in paths]
        for _, _, data in git_objects.blobs(self.root, objects):
            yield json.loads(data)

    def groups(self, batches):
        """One Git process for several nonempty groups. Exhaust it so a final read error is reported."""
        paths = [(index, path) for index, group in enumerate(batches) for path in group]
        values = self.read(path for _, path in paths)
        for _, rows in groupby(zip(paths, values, strict=True), key=lambda row: row[0][0]):
            yield {path: data for (_, path), data in rows}
