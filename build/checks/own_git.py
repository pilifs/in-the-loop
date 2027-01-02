"""Keep the Git and jj that a test starts out of the repository that started the test.

Git sets GIT_DIR and its like for a hook or an alias. The test runner drops them, but a test file that is started by itself
inherits them. A file whose tests set up a writer then takes one line: `from build.checks.own_git import setUpModule`."""
import os
import unittest
from unittest import mock


def without_git():
    """This environment without any GIT_ variable."""
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def setUpModule():
    """For all tests of the file that imports it. Afterwards the variables are back."""
    unittest.enterModuleContext(mock.patch.dict(os.environ, without_git(), clear=True))
