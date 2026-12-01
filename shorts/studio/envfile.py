"""Read-modify-write of the project's .env: the one place the dashboard keeps secrets (git-ignored, owner-only)."""
import os
import re

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def _write(path, lines):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("".join(line + "\n" for line in lines))
    os.chmod(path, 0o600)


def _key(line):
    return line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None


def set_values(path, values):
    """Add or replace KEY=value lines (everything else in the file stays) and update this process's environment."""
    for k, v in values.items():
        if not NAME.match(k):
            raise ValueError(f"'{k}' is not an environment variable name")
        if "\n" in str(v) or "\r" in str(v):
            raise ValueError(f"the value for {k} has a line break")
    lines, pending = _read(path), dict(values)
    for i, line in enumerate(lines):
        if _key(line) in pending:
            k = _key(line)
            lines[i] = f"{k}={pending.pop(k)}"
    lines += [f"{k}={v}" for k, v in pending.items()]
    _write(path, lines)
    os.environ.update({k: str(v) for k, v in values.items()})


def unset(path, keys):
    _write(path, [line for line in _read(path) if _key(line) not in keys])
    for k in keys:
        os.environ.pop(k, None)
