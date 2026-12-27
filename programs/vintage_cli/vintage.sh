#!/bin/sh
# Runs the program and hides what is typed meanwhile, which the program can't do itself.
# VINTAGE names the program, if it is not beside this script.

# The script can be called by a link.
program=${VINTAGE:-$(dirname "$(readlink -f "$0")")/vintage}
if stty -g >/dev/null 2>&1 </dev/tty; then
  # Of two scripts at one terminal, the first to end would show what is typed for the other. This one doesn't wait for its
  # turn: in a pipe, each could wait for the other. `/dev/tty` is one file for all terminals, so the lock needs the real name.
  # Without `ps` or `flock` there is no lock, and the program itself looks whether a line was shown.
  terminal=/dev/$(ps -o tty= -p $$ 2>/dev/null | tr -d ' ')
  if [ -c "$terminal" ] && [ -r "$terminal" ] && command -v flock >/dev/null; then
    exec 9<"$terminal"
    if ! flock -n 9; then
      echo "vintage.sh: another one runs at this terminal, and only one can hide what is typed. If this one asks for no" \
        "passphrase, call \`vintage\` itself. If both do, run one after the other and not in a pipe" >&2
      exit 2
    fi
  fi
  if ! settings=$(stty -g </dev/tty) || [ -z "$settings" ]; then
    echo "vintage.sh: cannot save terminal settings" >&2
    exit 1
  fi
  # Keep the program's status. Even if restoration fails, a file may already have been written.
  trap '
    if ! stty "$settings" </dev/tty; then
      echo "vintage.sh: cannot restore terminal settings. Run stty sane at this terminal" >&2
    fi
  ' EXIT
  trap 'exit 130' HUP INT QUIT TERM
  stty -echo </dev/tty || exit 1
fi
"$program" "$@"
