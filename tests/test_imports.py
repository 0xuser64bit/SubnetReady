"""Import-boundary guarantees for the foundation."""

import subprocess
import sys


def test_import_does_not_require_bittensor() -> None:
    code = (
        "import sys; import subnetready; import subnetready.cli.app; "
        "assert 'bittensor' not in sys.modules"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
