#!/bin/sh
# Runs the program and hides what is typed meanwhile, which the program can't do itself.
# VINTAGE names the program, if it is not beside this script.

# The script can be called by a link.
program=${VINTAGE:-$(dirname "$(readlink -f "$0")")/vintage}
if settings=$(stty -g 2>/dev/null </dev/tty); then
  trap 'stty "$settings" </dev/tty' EXIT
  trap 'exit 130' HUP INT QUIT TERM
  stty -echo </dev/tty
fi
"$program" "$@"
