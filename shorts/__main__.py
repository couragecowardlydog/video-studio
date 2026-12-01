import sys

from . import theme

theme.from_argv(sys.argv[1:])

from .cli import main  # noqa: E402

main()
