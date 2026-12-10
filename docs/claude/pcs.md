# The two PCs: the details

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- A session on one PC can be worked from the other without the other's
  checkout coming into it (the owner did so on 2026-11-26): `/remote-control`
  typed in the session on the laptop, and the session then showed in the
  Claude app on the desktop. Everything still runs on the PC the session
  was started on, with its checkout, its key and its tools, and that PC
  must stay on with the terminal open. The other PC's checkout is not
  touched: it needs its `git pull --ff-only` as ever.
- Why Git Bash does not work on the desktop, as far as it was looked into
  on 2026-11-22: Windows is set there to load every program at a random
  address, for the whole system ("Force
  randomization for images (Mandatory ASLR)" under Exploit protection;
  `(Get-ProcessMitigation -System).ASLR` says `ForceRelocateImages : ON`), and
  Git Bash is known to fail in just this way with that. It was not switched
  off to prove it: it is a security setting of that PC, not to be changed
  unasked.
