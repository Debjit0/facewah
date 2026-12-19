#!/bin/zsh
cd "${0:A:h}" || exit 1
export MPLCONFIGDIR="$PWD/.venv/mpl"
exec .venv/bin/python -m facewah
