"""Split text into lines the way Python, editors and Git count them."""

import io

BOM = "\ufeff"


def split_lines(text: str) -> list[str]:
    r"""Split on ``\n``, ``\r\n`` and ``\r`` only, keeping the line endings.

    ``str.splitlines`` also breaks on form feeds and Unicode separators, which
    shifts every later line number.
    """
    return list(io.StringIO(text, newline=""))


__all__ = ["BOM", "split_lines"]
