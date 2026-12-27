# Sound

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- The robot can record sound to a file and cannot listen to a file.
  Nothing in the repo records to a file: the model does it with the shell
  tool, told how by its `record-sound` skill (see "State on 2026-11-18"),
  and there is no tool that takes a sound file in, as `view_image` takes a
  picture. So a run can say that it made a recording and where the file
  is, and nothing about what is on it. What it can do since 2026-11-23 is
  hear speech in the room as it is spoken (see "Hearing").
- The microphone is the webcam's (see "The webcam"). The Pi has it as sound
  card `B100`, with `arecord` installed and the user in the `audio` group,
  so recording needs nothing installed. It gives mono, 16 bit, at 16,000 to
  48,000 samples a second (`arecord -D hw:CARD=B100 --dump-hw-params`), and
  its switch and level are `amixer -c B100 sget Mic` (on, 75%, on
  2026-11-22).
- The skill's recordings are WAV files in `~/robot-sound` on the Pi,
  `sound_<date>_<time>.wav`, mono, 16 bit, 16 kHz: 32 KB a second. Its
  command first records one second that it throws away, because the
  microphone wakes with a thump after a few seconds of rest.
- That thump is the webcam waking from USB power saving (measured on
  2026-11-22, on the 3 A+). The kernel puts the idle webcam to sleep two
  seconds after its last use: in `/sys/bus/usb/devices/1-1/power`,
  `control` is `auto`, `autosuspend_delay_ms` is 2000, and `runtime_status`
  goes from `active` to `suspended`. A recording that starts while it is
  asleep begins with a spike, about a third of full scale in the first
  tenth of a second after five seconds of rest or more, and less after a
  shorter sleep; one that starts while it is still awake has none (the room
  was not quiet, so the smaller figures are rough). So the second that
  is thrown away works by waking the webcam. Keeping it awake (`control`
  set to `on`) should do the same: not tried, and a setting of the Pi.
- A photo and a recording in one go is ONE shell command, and the skill has
  had two of them since 2026-11-22, added at the owner's request with a
  script fed over stdin that calls `manage_skills`. The owner had asked for
  a photo and then a recording, and the recording began about 5 s after the
  camera's light came on.
  - Where that time went, by the transcript and the files' times: the photo
    took 1.7 s, the model's next call 2.4 s (it had to be told the photo was
    done before it asked for the recording), and the second that is thrown
    away 1.2 s.
  - Two shell calls in ONE turn are no cure: `run_shell_command` is not
    `parallel_safe`, so they run one after the other. Asked for both "at the
    same time", the model sent the recording and a photo with `sleep 3` in
    front, expecting them side by side: the photo was taken two seconds
    after the recording had ended.
  - "A photo, then record": the thrown-away second runs in the background
    while the photo is taken, and the recording starts when both are done.
    Measured: 0.03 to 0.08 s from the photo's file to the recording's start.
    "Both at the same time": the recording runs in the background and the
    photo is taken meanwhile, 1.4 s into it. No thump at the start of
    either.
  - Tried through `tools.run_shell_command` with `HOME` set to a scratch
    folder, so that the commands' `~` led there, and then with a paid check
    on Haiku ("Take a photo and then record for 3 seconds"): one tool call,
    two "saved" lines, $0.0023. The check's photo and recording were
    removed.
  - The skill's text grew from 2,763 to 5,399 characters, and it is in
    every run's system prompt: about 650 tokens more. (On 2026-11-28 the
    skill was on demand on the Pi, so its text is in no prompt until a
    run fetches it: the owner sets the modes in the Skills Manager.)
- When the owner asks to hear a recording the Pi made, on a PC, run
  `.venv/Scripts/python.exe scripts/pi_sound.py` there (since 2026-11-22).
  It copies the Pi's newest recording to `~/RobotSound` on the PC, says what
  it holds and plays it to its end through the PC's speakers. `NAME.wav`
  after it takes that recording instead, `--file F.wav` one that is already
  on the PC, `--no-play` only says what it holds.
  - It returns when the recording has been played to its end, so give the
    command more time than the recording is long. It plays with Python's
    `winsound`, which Windows alone has: elsewhere it copies, describes and
    says where the file is.
  - A session cannot hear what was played. What it can go by is the line
    about the level, which the script prints before playing: the loudest
    sample and the average, as parts of full scale. It says so when every
    sample is 0 (silent), when the loudest reaches full scale (probably
    distorted there), and when the file is shorter than its header says (a
    recording that was cut off). The four recordings of 2026-11-22 had
    averages of 1.2% to 3.8% and loudest samples of 4% to 100%. What a
    quiet room reads was not measured, so a low figure is not proof of
    silence: ask the owner what they heard.
  - Unlike the photos, a recording needs no repair: Windows plays the WAV
    file as it comes.
  - It will not put recordings inside the checkout or inside a folder that
    OneDrive copies (`pi_photo.safe_folder`), and it only reads from the Pi.
    Recordings are personal, as photos are.
  - `tests/test_pi_sound.py` (39 tests, on every machine) gives it stand-ins
    for `ssh`, `scp` and the speakers, and makes its own WAV files. That a
    recording is heard was tried by hand, on the desktop.
- The Pi can make sound as well, since the evening of 2026-11-22: the owner
  plugged USB-powered stereo speakers into the 3 A+'s headphone socket.
  (That socket and those speakers are history since 2026-12-15: the sound
  now comes from one speaker on an I2S amplifier, see "The amplifier on the
  GPIO pins and one speaker" below. This point and the next ones up to
  that section are how it was before, kept for what was measured.)
  Their power comes from elsewhere, the Pi's one USB port having the
  webcam. On the Pi 4 (since 2026-12-07) the headphone socket is card 0
  under the same name, so the commands below hold as they are. Tried
  there on 2026-12-08: a clip played and was heard by the webcam's
  microphone, 21 dB above the room at its peak (see "Target device").
  The robot plays a sound file with the shell tool, told how by
  its `play-sound` skill (since 2026-11-23, see the next point). The one
  thing in the repo that plays sound is the `speak` tool, which plays the
  speech it has just made (see "Speaking").
  - A WAV file is played with `aplay -q -D plughw:CARD=Headphones,DEV=0
    FILE.wav`. `plughw` converts what the file has into what the socket
    takes, so the robot's own recordings (16 kHz, mono) play as they are;
    files of 44.1 and 48 kHz, mono and stereo, played too. The Pi has no
    sound server: `aplay` goes straight to the card.
  - The socket's own volume is `amixer -c Headphones sget PCM`: 0 dB, which
    it shows as 96%, and not muted, on that day. `amixer -c Headphones sset
    PCM 6dB-` lowers it by 6 dB and `6dB+` raises it again; `mute` and
    `unmute` in place of the figure switch it (tried on 2026-11-23: three
    steps down made a tone 17.7 dB quieter at the microphone). The speakers
    have a knob of their own.
  - How strong the speakers are at the microphone, with the socket at 0 dB
    and the knob where the owner had it: a tone came back at 1.6 to 2.2
    times the strength it was sent with that first evening (two pitches),
    and at 0.8 to 1.4 times on 2026-11-23 (four pitches). So a recording
    played back is about as strong there as the sound it holds was, or
    stronger. Captures held samples at the microphone's limit on both days.
    That alone does not show that the speakers are too loud: in one capture
    of 2026-11-23 a burst showed a second before anything was played.
  - `aplay` ends with code 0 whether or not anything sounds: it cannot know
    if speakers are plugged in, powered or turned up. The first tries that
    evening all "worked" that way while the speakers had no power.
  - A session cannot hear the speakers, but the Pi can: its microphone is
    in the same room. The test that settled it played a stereo file made
    on the spot (beeps of 880 and 1320 Hz in turn for six seconds, then
    660 Hz on the left channel alone and 1760 Hz on the right alone) while
    `arecord` listened, and then measured each pitch, in tenths of a
    second, at the times it should sound and at the times it should not.
    Without power every pitch stayed where the room's noise was (3 dB at
    most between the two); with power they stood 48 to 69 dB above it, both
    channels and every beep from the first. Typing and talking cannot make
    such a pattern.
  - A simpler test before it proved nothing: one tone, a spoken sample and
    a recording, judged by loudness alone. The owner was typing, and the
    bursts of that could have been taken for the speakers. Comparing the
    rise and fall of what was heard with that of the file told them apart
    (0.73 and 1.00 for the two real files once the speakers had power).
  - The scripts were fed over stdin and are not in the repo. They used the
    microphone for up to 20 s: see "Running and testing" on checks that
    use the webcam.
- Playing is ONE shell command as well, in the `play-sound` skill (since
  2026-11-23, see "State on 2026-11-18"). `f=""` at its start names the
  file: a path, a name alone for a recording in `~/robot-sound`, or nothing
  for the newest recording there. It plays the file to its end and prints
  "played PATH in N seconds", or "nothing played" with the reason.
  - It refuses a file that does not begin as a WAV file does (`RIFF`, four
    bytes of length, `WAVE`). `aplay` takes a file it does not know for raw
    samples, which would be noise from the speakers (its known behaviour,
    not tried here). A WAV file that `aplay` cannot play and a sound card
    that is not there come back as "nothing played" with `aplay`'s message.
  - Because it returns only at the file's end, the shell tool's limit of
    60 seconds matters: the skill has the model set `timeout_seconds` to
    600, and it did in both paid checks.
  - A play that is killed (that limit, STOP, Ctrl-C) stops at once. The
    kernel then logs `bcm2835-audio: failed to close VCHI service
    connection (status=-11)`, every time, and nothing is wrong: the audio
    service is gone from `/sys/kernel/debug/vchiq/state` as it is after a
    play that ended by itself, and what was played next was heard. `aplay`
    ended with SIGTERM leaves no such line.
  - Two plays at once are mixed. The socket has eight sub-devices (`aplay
    -l`): two files started 0.3 s apart were both heard, and neither
    waited for the other.
  - Tried through `tools.run_shell_command` with `HOME` set to a scratch
    folder, as the recording commands were, while the microphone listened.
    The files were soft beeps, each file with a pitch of its own, so that
    what was heard says WHICH file was played: the newest, the one named,
    one with spaces in its path. Each stood 52 to 63 dB above the room, the
    refused files left silence, and a file cut off by the tool's limit was
    heard up to there.
  - Then two paid checks on Haiku ($0.0026 and $0.0024), the real program
    on the real data folder (`ROBOT_DATA_DIR`) with `HOME` a scratch
    folder. A plain chat, "Play the newest recording": `get_skill`, then
    the skill's command to the letter, and the beeps of the newest file
    were heard. And an instruction with the skill list of `WebcamTest`,
    "Record sound for 5 seconds, then play that recording back": beeps
    were played while it recorded, and they were heard a second time when
    it played its recording. Both times the robot said that it could not
    hear what it had played.
  - The first try that morning heard nothing at all, while every command
    said "played": the speakers had no power, as on the evening they came.
    A test that hears nothing asks first whether they are on.
  - Strength in one pitch is a weaker proof than the pattern of the
    evening before. With people in the room its own noise reached 29 dB
    above the quiet level in a narrow filter, and a burst once 39 dB,
    where the test tones stood at 52 to 63. The times at which a pitch
    should and should not sound tell more.

## The amplifier on the GPIO pins and one speaker

Planned by the owner on 2026-12-04, built on 2026-12-15. The points dated
2026-12-15 come first: what was done and measured that day. The plan after
them, from the parts' documentation and from reading the code, is kept as
it was written; where the two differ (SD, the volume, one sound at a
time), the dated points hold.

- 2026-12-15: the parts came (the speaker is an "S.U HIBOX3070-K, 4 Ohm
  3W"), and at the owner's request `/boot/firmware/config.txt` on the Pi
  (the Pi 4) was changed as the Software point below says: `dtparam=audio=
  off`, `dtoverlay=vc4-kms-v3d,noaudio`, and under `[all]`
  `dtoverlay=max98357a,no-sdmode`. The Pi's README of overlays confirms
  both: `no-sdmode` leaves SD alone, and without it the driver takes
  GPIO4. The file as it was is kept beside it as `config.txt.before-amp`.
  The change takes effect at the next start, which also takes the
  headphone socket away: from then on the old speakers are silent.
- Built the same morning, as in the wiring table below, with the Pi
  switched off: the owner soldered the header and the screw terminal, put
  the amplifier on a breadboard and ran female jumpers to the header. Vin
  is on pin 2 (pin 4 is the listening light's, see "Hands-free"), as the
  notes had it until the owner's photo of 2026-12-24, which shows Vin on
  the breadboard's rail that pin 4 feeds (the point of that day). A photo
  of the wiring caught the 5V jumper one breadboard column to the right of
  Vin's, which would have left the amplifier unpowered; the owner moved it
  before starting the Pi. Check that column first if the speaker is ever
  silent.
- After the start (10:32): `aplay -l` lists one playback device, `card 0:
  MAX98357A [MAX98357A], device 0: bcm2835-i2s-HiFi HiFi-0`, the webcam's
  microphone is card 1 (`B100`), and `pinctrl get 18,19,21` shows the three
  pins as `PCM_CLK`, `PCM_FS` and `PCM_DOUT`. `vcgencmd get_throttled`
  said `0x0`. (GPIO20, pin 38, was not read. The driver takes it too, as
  its data in, though the amplifier has no wire there: by the kernel's
  source, and by `pinctrl get 20` on 2026-12-23, which says `PCM_DIN`. See
  "Target device", "The header's pins".)
- Within two minutes the watch had seen the owner and its conversation
  spoke: `aplay -q -D plughw:CARD=MAX98357A,DEV=0 .../say_938.wav`, chosen
  by `speaking.find_speakers` with no change of code. The card ran at
  48 kHz, 2 channels, S16_LE (`/proc/asound/card0/pcm0p/sub0/hw_params`):
  `plughw` turns the 24 kHz mono speech into that.
- The card has ONE sub-device (`Subdevices: 0/1` while it played), where
  the socket had eight: two plays at once no longer mix. Tried at 11:20
  with two silent files 0.5 s apart: the second `aplay` ended with code 1,
  `audio open error: Device or resource busy`, and the first played on.
- Heard, at the owner's request, at 11:19 (no run in progress, both
  devices free, 6 s into the watch's twenty): a 6 s mono file of 880 and
  1320 Hz beeps in slots of 0.5 s, four of the twelve slots silent, at a
  quarter of full scale, played through `plughw:CARD=MAX98357A,DEV=0`
  while `arecord` on `B100` listened. Each pitch was measured in the
  middle 0.3 s of every slot against the room's own level at that pitch,
  with the pattern's start found by the best fit (1.51 s into the
  recording; the play was started at 1.5 s). Every beep stood 72 to 76 dB
  above the room, every silent slot at most 19 dB, so all twelve slots
  came out as sent. The script was fed over stdin and its two files in
  `/tmp` removed; it is not in the repo.
  - That is louder at the microphone than the stereo speakers were (52 to
    63 dB on 2026-11-23, with another room noise), and the capture's
    loudest sample was 89% of full scale for a signal at a quarter of it.
    So the speaker at GAIN 9 dB is loud: if the owner finds it too loud,
    GAIN to Vin gives 6 dB (see "There is no volume to set" above).
  - During the 880 Hz beeps the 1320 Hz figure stood at 48 to 50 dB, some
    27 dB under the beep itself. Not a harmonic of 880; probably
    distortion near the microphone's limit. Not looked into further.
- The clicks. The owner hears a click at the start and at the end of every
  sound, and at no other time: the clocks starting and stopping, with SD
  not wired (`no-sdmode`), so the chip is never quiet. Measured at 11:30
  by playing one second of pure silence while `arecord` listened, peaks
  of the recording's first difference in 10 ms blocks: the end of the
  play gave a sharp click of 52 times the room's highest peak, falling to
  under 8 times within 30 ms; the start a smaller, broader rise to 12
  times. The kernel module has the SD control (`sdmode`, `sdmode-delay`
  among its strings), GPIO4 (pin 7) was a free input, and the capacitors
  the owner had (100 uF NP, 100 nF ceramic) are for the supply, not for
  this.
  - That check collided with the owner. It started 6 s into the watch's
    twenty with no run in progress, but the look before it had seen a
    person and started a `JustChat` conversation, whose run appeared and
    whose first sentence took the amplifier 0.3 s after the silence
    ended: the check's second play was refused as busy, and its
    recording held the microphone for the first seconds of that
    conversation. With a person in view of the watch, a free moment does
    not stay free: ask the owner to step out of view, or have the watch
    paused, before a check that plays or records.
  - The owner then put the two capacitors across Vin and GND at the
    amplifier: by ear, the click at the END was gone, the one at the start
    not.
  - Then SD was wired to pin 7 (GPIO4), and `config.txt` got
    `dtoverlay=max98357a` without `no-sdmode` (the file before is
    `config.txt.before-sdmode`). After the restart (11:52) `pinctrl get 4`
    showed `GPIO4 = output`, low between sounds, and by ear there was no
    click at the start or the end any more.
  - But speech crackled ALL the time, where before it had crackled a
    little just after the start. `get_throttled` was `0x0` and the kernel
    had nothing to say. A first guess, that 3.3 V on SD (the left channel
    alone) made speech 6 dB louder and so clipped, was wrong: the voice
    sample played at 0, -6 and -12 dB (12:04 and 12:06) crackled at all
    three levels.
  - Found by taking things out one at a time, by ear. With the 100 uF
    capacitor out (SD still on GPIO4): still crackling, so not the
    capacitors. With both capacitors back in and the SD wire pulled
    (14:00 or so): no crackle, and the click at the start back. So the
    crackle comes with SD on the GPIO pin: the chip in its left-channel
    mode, or the pin itself. Why was not found. A loop of the sample for
    this was stopped before its first play: the watch had seen the owner
    at the breadboard and started a conversation (13:59:43).
  - Left that way: SD not wired, both capacitors in, no crackle, the
    click at the start remaining. `config.txt` still has
    `dtoverlay=max98357a` (the driver drives GPIO4, which now goes
    nowhere); `config.txt.before-sdmode` is the file with `no-sdmode`.
    By ear later: with SD out, a sound starts with a click and a short
    crackle, then plays clean; SD back on pin 7, crackle again.
- The cure for the start, since 14:33 that day, at the owner's word: the
  amplifier's clock never stops. A trial first (14:18, again at 14:25 for
  the owner to hear, the camera covered), from a scratch ALSA device and
  with no setting changed: silence played through `dmix` for 30 s and the
  voice sample eight times over it. By ear every play started clean. Then
  made permanent, all of it settings of the Pi, none in the repo:
  - `/etc/asound.conf` (there was none): `pcm.amp_mix`, a `dmix` on
    `hw:CARD=MAX98357A,DEV=0` at 48 kHz, 2 channels, S32_LE, period 1024,
    buffer 4096 (85 ms), `ipc_key 98357`, `ipc_key_add_uid false`,
    `ipc_perm 0660`, `ipc_gid audio`; `pcm.amp`, a `plug` on it; and
    `pcm.!default`, an `asym` with `amp` for playback and `sysdefault` for
    capture (capture as before: the first card has none).
  - `/etc/systemd/system/robot-amp-silence.service`, enabled, `User=
    grobliro`, `Restart=always`: `ExecStart=@/usr/local/bin/amp-silence
    aplay -q -D amp_mix -t raw -f S32_LE -r 48000 -c 2 /dev/zero`.
    `/usr/local/bin/amp-silence` is a link to `/usr/bin/aplay`, so that the
    process is called `amp-silence`: the watch waits while a process
    called `aplay` runs (`watch.sound_in_use`), and would otherwise wait for
    ever. aplay refuses to run under another name ("command should be named
    either arecord or aplay"); the `@` has systemd tell it its name is
    `aplay` all the same.
  - `ROBOT_SPEAKER_DEVICE=default` added to `~/robot/.env`: `speak` plays
    through `default`, not through `plughw:CARD=MAX98357A,DEV=0`, which the
    silence now holds. Every run reads `.env` at its start; one that was
    running then keeps the old device (none was).
  - The `play-sound` skill: `aplay -q -D default`, and its point on one
    sound at a time became "Sounds mix".
  - Checked after: the service active with no restarts, the card at
    S32_LE 48 kHz, buffer 4096, `watch.sound_in_use()` empty,
    `speaking.find_speakers()` `default`. The silence player took 31 ms of
    processor a second (0.8% of the Pi's four cores), and 3.3 MB. The voice
    sample (48 kHz) and a saved speech (24 kHz, 8.0 s) played through
    `default` with code 0.
  - What else changes: sounds mix again, as on the socket; every sound
    reaches the speaker about 85 ms later (the buffer); 24 kHz speech is
    turned into 48 kHz by ALSA's own converter (no `speexrate` on the Pi);
    the amplifier is never idle, at about 2.4 mA at 5 V by its data sheet
    (some 12 mW), and it had no way to sleep anyway with SD not wired.
  - A check plays through `default`, never `plughw:CARD=MAX98357A`
    ("Device or resource busy"), and `fuser /dev/snd/pcmC0D0p` always
    names the silence player: it says nothing about whether a sound plays.
  - To undo: `sudo systemctl disable --now robot-amp-silence`, remove its
    unit, the link, `/etc/asound.conf` and the line in `.env`, and put the
    skill's command back to `plughw:CARD=MAX98357A,DEV=0`.
- A volume, since 16:14 that day, at the owner's word ("make the speaker
  quieter"): ALSA's `softvol` between the `plug` and the `dmix`, at 32 bits,
  so nothing is lost by turning it down.
  - `/etc/asound.conf` (the file before is `asound.conf.before-volume`):
    `pcm.amp_vol`, a `softvol` on `amp_mix` with the control `Speaker
    Playback Volume` on the card MAX98357A, -50 to 0 dB in 51 steps of 1
    dB; `pcm.amp` became a `plug` on `amp_vol`. The file's comment says how
    to read, set and keep the level.
  - Set to 40, -10 dB (`amixer -c MAX98357A cset name='Speaker Playback
    Volume' 40`, then `sudo alsactl --file /var/lib/alsa/asound.state
    store MAX98357A`). `amixer -c MAX98357A sget Speaker` reads it. The
    same day the owner had it at 45 (-5 dB), set and stored the same way,
    and at 16:59 had the robot itself put it back to 40 (below), where it
    stood that evening.
  - The silence player plays through `amp_vol` too, so the control exists
    from the start of the Pi; `softvol` makes it on first use, and only
    then can a saved level be put back. Two lines were added to its unit:
    `ExecStartPre=` plays 10 ms of silence through `amp_vol`, and
    `ExecStartPost=+` waits 2 s and runs `alsactl --no-init-fallback
    --file /var/lib/alsa/asound.state restore MAX98357A`, as root (the `+`).
  - Both were learnt the hard way. A control made by a program is LOCKED
    to it while it runs (`access=rw--lRW-`, the `l`): with the silence
    player making it, `amixer cset` said "Operation not permitted", root's
    as well. Made by the short play instead, which ends at once, it is
    `rw---RW-`. And `alsactl` run as the user could not lock
    `/var/lib/alsa/asound.state` ("Permission denied"). Checked after
    both: the level set to 50 by hand, the service restarted, the level
    40 again.
  - The robot sets it too since that evening, with `voice_settings`'
    `volume` (see "Speaking"), at the owner's request. The `play-sound`
    skill's point "There is no volume for you to set" became one that sends
    the robot to that tool. At 16:59 the owner asked the robot, in a
    `JustChat` conversation of the watch's, and it set and stored 40
    (`/var/lib/alsa/asound.state` written then); the owner heard the
    change ("volume changed when I asked").
- The `play-sound` skill (disabled that day) was changed by `manage_skills`
  in a script fed over stdin: `CARD=MAX98357A` in its command, one speaker
  on an amplifier in its text, the socket's level (`amixer`) replaced by
  "there is no volume for you to set", and a point on one sound at a time.
  The skill as it was is in `~/robot-data/tmp/play-sound.SKILL.md.before-amp`.
  No other skill named the socket.
- 2026-12-24, on the Pi 4 again: the card and the wires came over from
  the 3 A+ that afternoon (see "Target device"). The amplifier is card 0
  as before, the silence service runs, and the level is as the owner
  left it (36, -14 dB).
  - Heard at 17:16 as on 2026-12-15, with no run in progress and 6 s
    into the watch's twenty, this time through `default`: eight
    half-second slots of 880 Hz, 1320 Hz and silence at a quarter of full
    scale, each pitch measured in the middle 0.3 s of its slot against
    the room's level at that pitch in the second before the play. The
    880 Hz slots stood 41 to 42 dB over the room, the 1320 Hz slots 34 dB
    and the two silent ones under 5 dB: all eight as sent. The capture's
    loudest sample was 21% of full scale. The figures are not to be held
    against the 72 to 76 dB of 2026-12-15: the level is 14 dB lower now,
    and the room was measured another way.
  - A play of 4 s the same way two minutes later, with four cores busy
    and the webcam streaming, ended with code 0 and no low voltage (see
    "Target device").
  - The wiring as the owner's photo of that day shows it: Vin and GND
    come from the breadboard's two rails, which the Pi's pins 4 and 6
    feed, and not from pin 2, which has the bench supply's lead (see
    "Target device", "The header's pins"). BCLK, LRC and DIN are on pins
    12, 35 and 40, as the table below has them.

- The parts: Adafruit's "I2S 3W Class D Amplifier Breakout - MAX98357A"
  and its "Mono Enclosed Speaker with Plain Wires - 3W 4 Ohm". They would
  take the place of the stereo speakers, and of their USB power lead.
- I2S is sound as numbers on three wires: a bit clock, a left/right clock
  and the data. The chip turns the numbers into sound AND amplifies it, so
  the Pi's own headphone circuit is no longer used. The three pins are the
  Pi's fixed I2S pins, not a choice.
- The wiring. The breakout comes with its header pins and its screw
  terminal loose: they are soldered on first.

  | Amplifier | Pi's header | What it is |
  |---|---|---|
  | Vin | pin 2 or 4 (5V) | Power. 5V, not 3.3V: that rail cannot give the current, and 5V gives the full 3 W. |
  | GND | pin 6 (GND) | Ground |
  | BCLK | pin 12 (GPIO18) | Bit clock |
  | LRC | pin 35 (GPIO19) | Left/right clock |
  | DIN | pin 40 (GPIO21) | The data |
  | GAIN | not connected | 9 dB as it comes |
  | SD | not connected | The board's own pull-up keeps the chip on and mixes left and right into one |

  The speaker's two wires go into the screw terminal. Neither may touch
  ground: the chip drives both, there is no ground side.
- Power: the 5V pins come from the Pi's own supply. Speech at an ordinary
  volume should take a few hundred mA at most, with peaks towards 0.8 A
  at full volume. If loud peaks bring under-voltage warnings or restarts
  (`vcgencmd get_throttled`, see "Target device"), a capacitor of 220 to
  470 uF across Vin and GND at the amplifier is the usual cure. With a
  supply of 2.5 A, which the 3 A+ is meant for, the sum stays within it
  even at the worst (about 2.3 A); a weaker one would be marginal. The
  risk is a short dip of the voltage at a loud peak, more so with a thin
  or long power lead. A supply of the amplifier's own is planned too (see
  "Target device", its section "Planned: running from a battery").
- Software: nothing is installed. It is a kernel driver switched on in
  `/boot/firmware/config.txt`, with a restart after (mind the autostart,
  see "Running and testing"). These are settings of the Pi, the owner's:
  changed only when asked.
  - `dtoverlay=max98357a,no-sdmode`. Without `no-sdmode` the overlay takes
    a GPIO pin (4, as remembered) to drive SD, which is not wired here.
    Check both against `/boot/firmware/overlays/README` on the Pi.
    Adafruit's own guide uses `dtoverlay=hifiberry-dac` instead.
  - `dtparam=audio=on` becomes `off`: the headphone socket is then no sound
    card any more.
  - Perhaps `dtoverlay=vc4-kms-v3d` becomes `vc4-kms-v3d,noaudio`, if HDMI
    shows as a sound card of its own.
  - Why the last two matter: `speak` plays through the FIRST playback
    device `aplay -l` lists (`speaking.find_speakers`, see "Speaking"), and
    the headphone socket is card 0. Left on, the robot would most likely go
    on talking into the empty socket. After the restart `aplay -l` should
    list the amplifier first, or alone. `ROBOT_SPEAKER_DEVICE` overrules
    the choice, should the socket have to stay.
  - To go back: the old lines in `config.txt`, a restart, and the old
    speakers in the socket.
- What changes for the robot:
  - `speak` needs no change in the code: it plays through `plughw`, which
    turns its mono files into what the card takes.
  - The `play-sound` skill's command names the card (`plughw:CARD=
    Headphones,DEV=0`, above). The skill is in `~/robot-data` on the Pi and
    was not read for this plan: if it names the card so, it needs the new
    card's name, by `manage_skills` as it was made.
  - There is no volume to set: the chip has no mixer, so `amixer -c
    Headphones sset PCM ...` has nothing in its place, and the speaker has
    no knob. Two ways: the GAIN pin (3, 6, 9, 12 or 15 dB, by wiring it to
    GND or Vin, directly or through 100 kOhm: the steps are in Adafruit's
    guide), or a volume in software (ALSA's `softvol` in
    `/etc/asound.conf`), which works only for sound sent to that named
    device. `ROBOT_SPEAKER_DEVICE` can name it for `speak`; the skill's
    command would have to as well.
  - It may click softly where a play starts and ends, as the clocks start
    and stop. Listen first. The cure, if wanted: SD wired to a GPIO pin and
    the overlay without `no-sdmode`, which quiets the chip between plays.
    A GPIO's 3.3 V straight on SD selects one channel, not the mix of both
    (as remembered from the chip's data sheet: check it then).
  - The kernel's line about `bcm2835-audio` after a killed play (above)
    belongs to the headphone socket and should be gone with it.
  - One small speaker: mono, clear for speech, thinner than the pair and
    probably less loud. How strong it is at the microphone is to be
    measured again as above (the pattern of beeps), and the notes on the
    speakers' strength and on the left and right channel will not hold.
- Built: the speaker is named anew in `CLAUDE.md` ("Target device", and
  "Conventions" until 2026-12-27), `README.md` ("Hardware", "Sound",
  "Speaking"), `TOOLS_REFERENCE.txt`, "Speaking" and "Target device" in
  full, all on 2026-12-15.
