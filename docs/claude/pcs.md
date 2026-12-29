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
- A push from the desktop that is refused for want of a sign-in: on
  the evening of 2026-12-29 `git push` ended three times with `fatal:
  could not read Username for 'https://github.com': terminal prompts
  disabled`: twice as the last step of a PowerShell call that had
  committed just before, once as a call of its own. Each time the same
  push, given again a moment later, went through; the day's first push
  had gone through at once. Git's sign-in helper there is `manager`.
  Why a try finds no sign-in is not known; nothing was changed for it.
  `git status -sb` after a push says whether it arrived (`[ahead 1]`
  where it did not).

## How the two PCs were set up, and how they reach the Pi

Moved here from `CLAUDE.md`, "The two PCs" and "Reaching the Pi", on
2026-12-27, when that file was cut down to the rules themselves.

- The laptop is where all the work up to 2026-11-20 was done; the
  desktop has a checkout since 2026-11-22.
- Until 2026-12-27 `CLAUDE.md` said of Claude's own notes that "its
  memory folder is kept per PC". That no longer held: a session on the
  laptop read the desktop's notes on 2026-12-21. The rule it stood
  behind is as it was: what a session on the other PC must know goes
  into `CLAUDE.md` or these files, and is pushed.
- A PC's `.venv` is for the unit tests. The desktop's was made with `py
  -3.13 -m venv .venv` and `.venv/Scripts/python.exe -m pip install -r
  requirements.txt`; it has Python 3.13.5, as the Pi has, and the
  laptop's has 3.12.
- The Pi's `~/.ssh/authorized_keys` holds two keys, one per PC; the
  desktop's is marked `robot-desktop`, and was made and added on
  2026-11-22. A key there decides who gets into the Pi: one is added only
  when the owner asks, and the owner does the adding.
- What Git Bash does on the desktop: its tries end in `dofork: child -1 -
  forked process ... died unexpectedly, ... exit code 0xC0000142`, or in
  an exit code and nothing else. Git Bash cannot start a second process
  there. `git` itself works.
- Each PC has a `pi` entry in its own `~/.ssh/config`: the Pi's IP
  address as `HostName`, `User grobliro`, and `HostKeyAlias robot.local`,
  which has ssh look the Pi's host key up under that name whatever the
  address is. On the laptop `ssh pi` works from both PowerShell and Git
  Bash; the desktop has PowerShell only.
- That address is given out by the router of the network the Pi is on
  (DHCP). It can change there, and on another network it is a different
  one. A PC's entry holds the address the Pi had when the entry was last
  put right, so after the Pi has moved to another network (as on
  2026-11-22, see "Getting back on the Wi-Fi") `ssh pi` times out on a PC
  not used since. The same happens when the SD card moves to another
  board, as on the evening of that day: the router goes by the radio's
  own address, which belongs to the board, and gives the Pi another one.
  The addresses are not written down in the repo.
- `pi-local` is the same Pi by its name, `robot.local`. It uses mDNS,
  which Git Bash's ssh cannot resolve and which fails intermittently from
  PowerShell; retrying usually works.
- When neither answers, the Pi is off or on a network the PC is not on.
  So it was on the evening of 2026-11-27; the next morning the Pi
  answered at its old address.
- A PC is set up for the Pi once, as the desktop was on 2026-11-22: a key
  (`ssh-keygen -t ed25519`), the two entries in `~/.ssh/config`, and the
  Pi's host keys in `~/.ssh/known_hosts` under the name `robot.local`,
  copied from the lines of the address at which the owner had accepted
  them. Then the owner adds the public key on the Pi; until then every
  login from that PC's sessions is refused.
