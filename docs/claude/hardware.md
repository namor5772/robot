# Target device

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- On 2026-12-25 the robot got its head, by the owner's hands: the webcam
  sits on the pan-tilt kit, the kit is stuck to the robot's base with
  double-sided tape, and the kit's two servos are in the servo board's
  channels 0 (pan) and 1 (tilt). All of it, and what was measured, is in
  `docs/claude/head.md`, "Tuned through the camera, 2026-12-25". What
  bears on the device itself:
  - The camera no longer looks one way. What a photo shows, and what the
    watch sees, depends on where the head points (55 degrees across, 31
    high, of a head that turns 95 degrees left to 76 right and 18 down
    to 70 up). Since that day the watch turns it by itself (see "The
    watch", "The head follows").
  - The webcam's microphone is beside the two servos. Held, they make
    the room 5 dB louder there; a robot that listens closes it while the
    watch turns the head.
  - The same bench supply feeds the Pi (pins 2 and 9), the amplifier and
    the servo board (its screw terminal). `get_throttled` stayed at
    `0x0` through every sweep of the servos; the one low-voltage flag of
    the day came in the first seconds of a start (the point on the
    voltage, below).
  - The Pi was started five times that day, each time with the power
    off first: twice after a spoken "bye" or "shut down" had switched it
    off, once after a servo's plug was turned round.
  - Nothing on the header changed: the picture and the table below are
    as they were on the evening of 2026-12-24.
- On 2026-12-24, at 16:58, the owner started the Pi 4 again, with the
  card and the wires of the 3 A+ (the next point)
  ("I have just replaced the rp 3 a+ with the rp 4 4GB the wiring on the
  rp side should be unchanged. Just confirm that all is OK", with a photo
  of the bench from above). What the photo showed and what was read on
  the Pi from the desktop, from 17:10 on, with no run in progress:
  - The board: `Raspberry Pi 4 Model B Rev 1.5`, 3,795 MB in all and
    3,583 MB available, the 2 GB of swap unused, 42 degrees idle. The
    router gave it another address once more, and `ssh pi-local` answered
    at the second try.
  - The card is the one that was in the 3 A+ that morning: I2C is on, the
    checkout clean and level with GitHub, `dwc_otg.fiq_fsm_mask=0x3` on
    the boot line (no harm here). The Pi carried the time of its last
    shutdown (16:36) until the network gave it the right one: its device
    files are dated 16:36, and so is the name of the chat the watch
    started in the first minute, which ran until 17:07.
  - The wiring, wire by wire, is under "The header's pins" below ("Seen
    in the owner's photo on 2026-12-24"). In short: eight wires, each on a
    pin that suits it; the Pi's power socket is empty, and the bench
    supply feeds the Pi through pins 2 and 9.
  - What the kernel has: card 0 `MAX98357A`, the only playback device,
    and card 1 `B100`; `/dev/video0`, the webcam on port 2 of the board's
    own hub; `pinctrl get 2,3,4,18,19,20,21,24` as on the 3 A+ that
    morning (`SDA1`, `SCL1`, GPIO4 an output and high, the four `PCM_`
    pins, GPIO24 an output and low). `/dev/i2c-1`, and beside it
    `/dev/i2c-20` and `/dev/i2c-21` where the 3 A+ had `/dev/i2c-2`:
    adapters that are not on the header. `robot-amp-silence` and
    `robot-wifi` running, the watch on and looking, autostart off. No
    keyboard on the USB and no screen (the photo's two HDMI sockets are
    empty, and the kernel says "Cannot find any crtc or sizes").
  - The sound, at 17:16: eight half-second slots of 880 Hz, 1320 Hz and
    silence through `default`, at a quarter of full scale with the
    speaker's level as found (36, -14 dB), while `arecord` on `B100`
    listened. All eight were heard as sent: the tones 33 to 42 dB over
    the room at their pitch, the silent slots under 5 dB. So the three
    signal wires, the amplifier's power, the speaker and the microphone
    work on this board. The method is that of 2026-12-15 (see "Sound");
    the script was fed over stdin and its two files in `/tmp` removed.
  - The voltage. `vcgencmd get_throttled` said `0x50000` from the first
    look: bit 16, under-voltage has occurred, and bit 18, throttling has
    occurred. The kernel's log has it once, "Undervoltage detected!" at
    9.3 s of the start and "Voltage normalised" at 11.3 s. Those are the
    first two readings of the driver that asks every two seconds
    (`rpi_volt`), so the dip came at some moment between the power coming
    on and second 9, and was over by second 11.
  - Then the supply under load, at 17:18: one, two and four busy cores
    for 8 s each (`sha256sum /dev/zero`), the four kept busy for 18 s in
    all, with a play of beeps and 100 frames of the webcam's stream on
    top at the end, and the flag read about five times a second. In 167
    readings under load bit 0 was never set, the kernel logged no second
    line, and the clock stayed at 1,800 MHz; 65.7 degrees at the most,
    53.5 five seconds after. So the two leads hold what this board asks
    for at its busiest. What dipped at the start was not found: the
    moment the supply is switched on is a session's guess. A restart
    would say whether every start does it, and was not done unasked.
  - Not every start does, by what 2026-12-25 told. The owner started
    the Pi five times that day (07:30, 07:54, 08:06, 10:37 and 12:48).
    `get_throttled` said `0x0` after each of the first four, through
    all the sweeps of the head's servos, and `0x50000` after the fifth,
    with the same two lines at the same place: "Undervoltage detected!"
    9 s after that start and "Voltage normalised" 2 s later. At all
    five the servo board had its power from the same supply; at the
    fifth the watch's first look saw the owner and turned the head in
    those same seconds (see "The watch", "The head follows"). Which of
    it dipped the voltage is not known: the dip of 2026-12-24 came with
    no servo board wired at all. The six moves of the head in the
    quarter of an hour after it brought no further line.
  - The unit tests, after the deploy of that day's notes (17:42): all
    2,329 pass on this board (4 skipped) in 71 s, 76 with the start of
    Python; 47.7 degrees before and 51.1 after, the flags as they were.
  - No setting of the Pi was changed. The listening light's pin was
    switched on for two seconds and back, to see the lamp through the
    webcam, which does not have it in view (see "Hands-free"). On the
    desktop, `HostName` under `Host pi` got the new address.
- On 2026-12-17 the owner put a backup card (an image of the day before)
  into the Raspberry Pi 3 Model A+ again, "trying" it (`Raspberry Pi 3
  Model A Plus Rev 1.1`, 415 MB usable, 414 MB of swap, another address
  from the router), and it stayed there until 2026-12-24 (the point
  above). What that board needs and the Pi 4 does not:
  - `dwc_otg.fiq_fsm_mask=0x3` at the end of the one line of
    `/boot/firmware/cmdline.txt`, there since that day at the owner's
    word (the line before it is `cmdline.txt.before-fiq`). Without it the
    webcam on that board's USB controller (`dwc_otg`) stops answering
    after about one photo in five and in the end leaves the bus until the
    Pi is restarted; the watch, with a photo every twenty seconds, lost
    it within minutes, seven times that day. With it the camera and the
    microphone work at the same time, as on the Pi 4. All of it, measured,
    is in `docs/claude/watch.md`, "The camera's turn". The option is on
    the card, so it goes with the card to another board, where it does no
    harm; a card made from an older image does not have it.
  - A webcam that is gone from `lsusb` there comes back with a restart
    of the Pi (`sudo systemctl reboot`); it need not be plugged in again.
  - One USB port: the webcam or a keyboard, not both without a hub.
  - The unit tests take about 110 s there (2,183 on that day).
- Raspberry Pi 4 Model B (`Raspberry Pi 4 Model B Rev 1.5`, the 4 GB one)
  since 2026-12-07. The owner moved the SD card from the 3 A+ and told a
  session of it the next morning ("I did change the Pi recently"), when
  `ssh pi` no longer answered. The day is read from the Pi's own traces:
  `/var/lib/bluetooth` has a folder for each radio the card has seen, and
  the one of this board's radio was made on 2026-12-07 at 14:08. The owner
  made an image of the 32 GB card on the laptop that day. What was read and
  measured on 2026-12-08, with an interface of the owner's open and a run
  going:
  - Memory: 3,795 MB in all, 3,508 MB available. The swap grew by itself
    with it: the zram device is 2 GB now (zstd, swappiness 60 as before).
    `/tmp` is a RAM disk of 1.9 GB. So memory no longer limits what runs
    at once: the rule for child runs (110 MB free for each) now ends at
    `spawn.MAX_CHILDREN`, 8 for the whole tree, and no longer at two. The
    figures for single programs further down (77 MB a run, about 80 MB an
    interface) are those of the 3 A+ and were not taken again.
  - Speed: 4 cores at 600 to 1,800 MHz. Importing the SDK takes 4.2 s (10
    on the 3 A+), measured twice. The test suite: 1,818 tests in 63 s, 68 s
    with the start of Python, 2 skipped (89 s for 1,684 tests on the 3 A+).
  - Temperature: 45.7 degrees idle and 53.0 right after the test suite,
    `vcgencmd get_throttled` says `0x0`. The soft limit of 60 degrees
    described below belongs to the 3 A+ and the 3 B+ alone; this board
    slows itself down from 80 degrees, by the documentation, which was not
    reached. No cooling was looked at. The kernel's trip point is 110
    degrees as before.
  - USB: four ports, two of USB 2 and two of USB 3. `lsusb -t` shows the
    board's own hub (VIA Labs, four ports) with a keyboard on its port 3
    and the webcam on its port 4, and nothing on the USB 3 side. So the
    webcam and a keyboard are in at the same time, with no hub of the
    owner's.
  - Sound cards: `Headphones` is card 0 as on the 3 A+, the webcam's
    `B100` is card 1 (it was 2 there), and the two HDMI sockets are cards
    2 and 3 (`vc4hdmi0`, `vc4hdmi1`), which the 3 A+ did not list. The
    first device `aplay -l` lists is still the headphone socket and the
    first of `arecord -l` still the webcam, so `speak` and
    `microphone_listen` choose as before, and the skills name the card.
    Tried later that morning at the owner's word, with no run going
    (`~/robot-data/runs` empty): the system's own `Front_Left.wav` and
    `Front_Right.wav` played with `aplay -q -D plughw:CARD=Headphones,DEV=0`
    (exit 0, 1.5 s each) while `arecord` on `plughw:CARD=B100,DEV=0`
    recorded 6 s. Against 3 s of the room just before, the recording was
    9.9 dB louder on average and 21.1 dB at its peak (-6.2 dB of full
    scale against -27.3). So the speakers are in this board's socket and
    switched on, and the microphone hears them. The socket's volume was
    0 dB (96%), not muted, and `get_throttled` stayed `0x0`. The room was
    not silent (-36 dB on average), so the peak is the figure to go by.
    Then the microphone by the tool's own path, again with no run
    going: `hearing.find_microphone()` gave `plughw:CARD=B100,DEV=0`
    ("Brio 100"), 2 s of the room had a peak of 754 of 32,768, and
    `hearing.listen({"seconds": 9})` while four of the system's clips
    played returned, after 11.1 s, `Microphone transcript (9.0 s through
    Brio 100, transcribed by grok-voice-transcribe-2.0 in 1.1 s, about
    $0.0003): "Front, left, front, right, front, center, rear, left."`,
    which is every word that was played. The microphone's level was as
    on the 3 A+ (`amixer -c B100 sget Mic`: 75%, 24 dB, on).
    Earlier that morning a run of the owner's had spoken: three
    `speech_*.wav` files from 09:34 to 09:36 in `~/robot-sound`.
  - The webcam is `/dev/video0` as before (`uvcvideo`, "Brio 100", YUYV
    and MJPG up to 1920 x 1080). Tried that morning at the owner's word,
    with no run going: the `v4l2-ctl` command of "The webcam" (in
    `pictures.md`), writing to `/tmp`, ended with 0 and gave a JPEG of
    1920 x 1080 and 215 KB. Looked at on the laptop: a sharp picture in
    true colours, rightly exposed. The file was then deleted on both
    machines; it never was in `~/robot-photos`.
  - The screen is the same text console, 240 columns by 67 rows (this
    board's sockets are micro-HDMI, so by another cable or an adapter).
  - The network: joined by itself, on the 5 GHz band (5,805 MHz, -47 dBm),
    power saving off. The router gave the board another address, as at the
    last move, and `ssh pi-local` worked at the first try.
  - The card: 29 GB, 5.4 GB used. The system, Python 3.13.5 and tmux 3.5a
    are the card's and unchanged. `config.txt` is unchanged too: its
    `[cm4]`, `[cm5]` and `[pi5]` parts apply to none of the three boards.
  - One text on the Pi still described the 3 A+: the `cpu-temp` skill
    said "this Pi, a 3 Model A+, starts to slow itself down at 60
    degrees" and named 1.4 and 1.2 GHz. Changed the same day at the
    owner's word, as on 2026-11-23: one line, through `manage_skills`
    with a script fed over stdin, the rest and the mode left as they
    were. It now says that this Pi, a 4 Model B, starts to slow down at
    80 degrees, with 85 as its limit, and runs at up to 1.8 GHz below
    that (the documentation's figures, not measured). Tried with the
    paid question of that day on Haiku (0.24 cents): a reading of 46.3
    degrees, "comfortable", and that it slows down only at 80. The
    system prompt names no model.
  - The supply: one of 5 V and 3 A, the owner said that morning, and
    that there had been a low-voltage warning "a while back". When, on
    which board and by which cable is not known, and the Pi keeps no
    log of an earlier start. Since this start (08:42) there was none:
    `get_throttled` `0x0` after 66 minutes that held the test suite and
    the checks above, no "Undervoltage detected" in the kernel's log,
    and `rpi_volt`'s alarm at 0.
  - Then under load, with no run going: all four cores busy
    (`sha256sum /dev/zero` four times) and the webcam streaming
    1920 x 1080 for 60 s, read every 5 s. The flags stayed `0x0`
    throughout and after, the clock at 1,800 MHz. So this supply held
    with the webcam and the keyboard on the USB ports (they ask for
    500 and 100 mA by `lsusb -v`); the speakers have their own power.
    Bit 0 and bit 16 of `get_throttled` are the ones to look at if the
    warning comes back, and they are lost with a restart.
  - The same minute showed the heat: 46.7 degrees idle, 60 after 15 s,
    70.1 after 55 s and still rising, 58.4 ten seconds after the load
    ended. A few minutes of four busy cores would reach the 80 degrees
    at which the board slows down. What cooling the board has was not
    asked. The robot's own work is far from that load (the thinking is
    done elsewhere); the test suite ended at 53.
  - On 2026-12-10 a check went past that point, and programs failed
    there. It ran YOLOE's model sizes over 83 photos for minutes on end
    with four cores busy (see "Looking with YOLOE" in
    `docs/claude/watch.md`), beside the watch's looks and the check's own
    paid runs. At 14:01 the Pi was at 83.2 degrees and `get_throttled`
    said `0xe0000`: bits 17 to 19, the clock capped, throttled, the soft
    temperature limit reached. Bits 0 and 16, the voltage, were clear,
    and nothing is overclocked (`config.txt` sets no `arm_freq` or
    `over_voltage`). In the four minutes from 13:58, Python programs
    failed in ways that are no fault of their code: three of the
    owner's watch looks (`invalid syntax (<string>, line 25)`, `code:
    co_varnames is too small`, `exit code -11`, a segmentation fault)
    and five of the check's own runs alike. Those looks did no harm (a
    failed look changes nothing and the next minute tries again). The
    check went on with two cores, pausing above 76 degrees: 70 to 77
    degrees for 35 minutes, and one more look of the owner's failed
    (14:14, a run that ended without a result), so it was stopped. Of
    the 454 looks that day until then, those four were the only ones
    that failed, all in the minutes of the check. So under a load that
    lasts, this board runs programs wrongly: often above 80 degrees,
    now and then at 75. Whether the processor, the memory or the supply
    under load is to blame was not found out (the kernel's
    `exception-trace` is off, and it logged nothing). A heatsink or a
    fan would be the first remedy to try, which the owner was told; the
    rule for checks is in `CLAUDE.md`. A look of the watch, once a
    minute, was never such a load: the API's took 5.4 s of one core,
    YOLOE's about 3 s on two. Since 15:52 that day YOLOE looks every ten
    seconds (see "Every ten seconds" in `docs/claude/watch.md`): 3.6 s
    of processor time a look, about a third of one core all the time.
    With that and a conversation of the watch's listening, the Pi was at
    56.4 degrees from 15:52 to 16:06, and no look failed.
- Before it, a Raspberry Pi 3 Model A+ from the evening of 2026-11-22: 512 MB RAM (about
  415 MB usable), 4 cores at up to 1.4 GHz. Until then a Raspberry Pi Zero
  2 W: the same memory, 1.0 GHz. The owner moved the SD card from the one
  board to the other and changed nothing else. What the move showed:
  - The card started on the other board as the same machine: same name, same
    keys, same user, checkout and data as they were, `ssh` without a
    warning. cloud-init ran its stages and set nothing up again (it is the
    same instance, see the card's own move below).
  - It joined the Wi-Fi by itself, at the second start of that evening
    within a minute. The saved networks are tied to `wlan0`, not to a
    radio's own address. The other board has another radio, though, and the
    router gave it another IP address: `ssh pi` timed out on the PC and
    `ssh pi-local` worked at the first try (see "Reaching the Pi").
  - Memory is the same (415 MB, and 414 MB of compressed swap), so the
    memory figures in this file hold, and with them the rule for child runs.
    Times do not: importing the SDK takes 10 s here (15 on the Zero), and
    the test suite 70 s in the checkout (80). What this file dates before
    that evening was measured on the Zero 2 W.
  - The radio has both bands here: `iw list` shows 13 channels from
    2,412 MHz and 19 from 5,180 MHz, and a scan found 10 networks on the one
    band and 6 on the other. The Zero had the first band only. The Pi stayed
    on the network and the band it was on, with power saving off as before.
  - The board has ONE USB port, a full-size one, and it is a host port as
    built (`lsusb -t`: a `dwc_otg` root hub with one port). The webcam and
    the keyboard's receiver cannot both be in it without a hub: that evening
    the receiver was in it at the start and the webcam from 21:19 (`sudo
    dmesg -T | grep usb`).
  - The webcam is `/dev/video0` as before. Its microphone is still the sound
    card NAMED `B100`, but its number went from 1 to 2: this board has a
    headphone socket, which is card 0 (`bcm2835 Headphones`). The skills
    name the card, so they work unchanged: all four commands of
    `take-photo` and `record-sound` were run on this board, and so were two
    runs of the owner's with a photo and a recording.
  - That headphone socket is a way to make sound that the Zero did not
    have. Later that evening the owner put speakers on it (see "Sound").
  - `vcgencmd get_throttled` said `0x80000` from the first look, 37 minutes
    after the start: bit 19, "soft temperature limit has occurred". The
    limit is 60 degrees by default, where the firmware lowers the clock
    (from 1.4 to 1.2 GHz; the documentation's text names the 3 B+, and its
    `temp_soft_limit` entry says "3A+/3B+ only"). That evening it was not
    seen to happen: 44 to 46 degrees idle, 50.5 at the hottest during the
    test suite, the clock at 1,400 MHz. No bit for low voltage was set.
  - It was seen on 2026-11-23, with all four cores loaded (`sha256sum
    /dev/zero` four times): from 41 degrees the Pi was at 60 within 20
    seconds. There bit 3 came on ("soft temperature limit active",
    `0x80008`), `vcgencmd measure_clock arm` went from 1,400 to 1,200 MHz
    and the core's voltage from 1.365 to 1.26 V. For the 20 seconds
    watched it switched on and off about once a second and the temperature
    stayed at 59 to 60; with one core loaded it was back at full speed at
    58. So one busy half minute is enough to set bit 19. Stronger
    throttling, by the documentation, comes between 80 and 85 degrees on
    every model, 85 being the limit: not reached here. The kernel's own
    trip point is 110 degrees (`critical`).
- 64-bit Raspberry Pi OS Lite (Trixie), Python 3.13.5, no tkinter
- Hostname `robot.local`, user `grobliro`, repo checkout at `~/robot`
- Virtual environment: `~/robot/.venv` (created with `--system-site-packages`)
- API keys: `~/robot/.env` (`ANTHROPIC_API_KEY=...`, and since 2026-11-23
  `XAI_API_KEY=...` for hearing and speaking, see "Hearing" and "Speaking"). Never commit it; `.env` is
  in `.gitignore`.
- The program's data: `~/robot-data` (outside the checkout on purpose).
- Passwordless sudo is enabled for `grobliro` (the user set it up on
  2026-11-15 in `/etc/sudoers.d/010_grobliro-nopasswd`).
- `/tmp` is a RAM disk. Importing the Anthropic SDK takes about 4 s on the
  Pi 4 (10 s on the 3 A+, 15 s on the Zero 2 W) and one process uses about
  77 MB.
- Swap is compressed memory, not the SD card: a zram device with zstd, set
  up by the `rpi-swap` package, swappiness 60. It was 415 MB on the two
  boards with 512 MB and is 2 GB on the Pi 4. What sits idle is
  squeezed to about a quarter of its size once memory gets short (121 MB
  into 30 MB, measured on 2026-11-19). So a program that is open but idle
  costs far less than its size, and the kernel's "available" figure, which
  counts only what can be had without swapping, can rise when one more
  program is started.
- The SD card is a 32 GB card (29.1 GiB) since 2026-11-19, and the system
  partition fills it: 29 GB, of which 2.7 GB is used. Before that it was a
  16 GB card. The owner keeps an image of the 16 GB card on the laptop (the
  state of that morning; it fits any card of 16 GB or more). What the move
  showed, since restoring a backup goes the same way:
  - The image was read with Win32 Disk Imager, with the Pi shut down, and
    written to the new card with Raspberry Pi Imager ("Use custom"). The
    copy started as the same machine: same name, same keys, `ssh pi` without
    a warning.
  - The system had been set up through cloud-init: Raspberry Pi Imager put
    `user-data` and `meta-data` on the boot partition, and `cmdline.txt`
    carries `ds=nocloud;i=<instance>`. A copy has the same instance name, so
    nothing is set up again. Writing a copy WITH the Imager's customisation
    settings would give it a new one, and the first start could then reset
    the name, the password and the keys.
  - The system does not enlarge itself on a larger card, cloud-init or not.
    `sudo growpart /dev/mmcblk0 2` (try `--dry-run` first) and `sudo
    resize2fs /dev/mmcblk0p2` did it while the Pi was running, with no
    restart and with an interface of the owner's open. The partition keeps
    its start and the disk its identifier, which is all that
    `root=PARTUUID=...` in `cmdline.txt` goes by. `raspi-config
    --expand-rootfs` does it with `fdisk` and a step at the next start (read
    in its script, not tried here).
  - A copy onto a card writes and verifies only the image's own length, here
    the first 14.6 GB. The rest of the new card was therefore tested in
    full: 23.8 GB written over the free space, in files whose every 4 KB
    block carries a stamp of its place, and all of it read back right, up to
    the card's last block (16 MB/s writing, 22 MB/s reading, 50 minutes).
    Its size is proven and needs no second test. The script was fed over
    ssh and is not in the repo.
  - `sudo dpkg --verify` checks every installed system file against its
    checksum (two minutes). On this Pi it always reports one file,
    `/usr/lib/modprobe.d/g_ether.conf`, which the tool of its own package
    (`rpi-usb-gadget`) rewrites. That is not damage.
  - A backup of the card as it is now is a 29 GB file and needs a card of
    32 GB or more.
  - The Pi keeps no log across restarts (the journal is in memory), so the
    messages of an earlier start cannot be read afterwards.
- The Pi can have a keyboard and a screen attached. The screen is a text
  console (tty1) of 240 columns by 67 rows on 1920 x 1080, in UTF-8, with the
  kernel's own font and no mouse service. The screen is the same on the
  3 A+; the keyboard's receiver shares that board's one USB port with the
  webcam (see above). In everyday use on the 3 A+ the port had the webcam,
  so there was no keyboard at the Pi, and it ran with no screen as well
  (see "Starting by itself"). On the Pi 4 both were attached again (seen
  on 2026-12-08), the keyboard until 2026-12-17; on 2026-12-24 that board
  had neither (the point of that day, above).
- The `[exited]` screen (2026-12-08). The owner sat at the Pi 4 with its
  keyboard, saw `[exited]` on the screen and could not get to a prompt.
  The autostart had put the interface on console 8 (08:42 that day), the
  interface had ended, and tmux's last line stayed there: `openvt`
  started nothing else on that console, so nothing reads its keys. The
  login shell was on console 1 the whole time (`ps -t tty1`), and
  `/sys/class/tty/tty0/active` said `tty8`. `sudo chvt 1` over ssh showed
  the prompt; Alt+F1 at the keyboard does the same. `ui.sh` typed there
  joins an interface that is running elsewhere.
- Looked at on 2026-11-28: `Raspberry Pi 3 Model A Plus Rev 1.1`, the card
  29 GB with 3.0 GB used, tmux 3.5a, 263 MB available with nothing of the
  robot running, and 182 MB with the owner's interface up and one run
  going.

## The header's pins

Which pin of the 40-pin header has what, gathered on 2026-12-21 from the
single topics' notes, when the owner asked for "the picture of the header
with the taken pins". The picture is `docs/header-pins.svg`, shown in
`README.md` ("The header's pins"). The Pi could not be reached that day:
nothing in this section was read on it until 2026-12-23, when eight pins
were (the point "Read on the Pi" below), and no wire was seen until the
owner's photo of 2026-12-24 (the point "Seen in the owner's photo"),
from which the table is as it stands. The servo board's four pins are
from that evening, when the owner wired it and it answered (the last
point of this section).

| Pin | Is | Has | How sure |
|---|---|---|---|
| 1 | 3.3 V | The head's servo board, VCC | Wired on the evening of 2026-12-24, by the owner's word; not seen. The board answers, so its chip has power |
| 2 | 5 V | The bench supply's plus lead, 5.1 V: it feeds the Pi here | Seen in the photo of 2026-12-24 |
| 3 | GPIO2 | The servo board, SDA | Wired on the evening of 2026-12-24: the board answered on the bus |
| 4 | 5 V | To the breadboard's + rail: the amplifier's Vin, the listening light's 150 Ohm and LED, and the busy light's resistor and LED | Seen in the photo, but for the busy light's, which came after it: by the plan, not seen |
| 5 | GPIO3 | The servo board, SCL | Wired on the evening of 2026-12-24: the board answered on the bus |
| 6 | GND | To the breadboard's - rail: the amplifier's GND, and the two lights' transistors | Seen in the photo, but for the busy light's, which came after it: by the plan, not seen |
| 7 | GPIO4 | No wire. The amplifier's driver drives it (SD) | Since 2026-12-15; empty in the photo |
| 9 | GND | The bench supply's minus lead | Seen in the photo of 2026-12-24 |
| 12 | GPIO18 | The amplifier, BCLK | Seen in the photo, and heard that day |
| 14 | GND | The servo board, GND | Wired on the evening of 2026-12-24, by the owner's word; not seen. The plan had pin 9 until that day, and pin 14 was a session's suggestion |
| 18 | GPIO24 | The listening light: 2.2 kOhm, then the transistor's base | Seen in the photo |
| 22 | GPIO25 | The busy light: 2.2 kOhm, then its transistor's base | Wired by 2026-12-29, by the owner's word; not seen. Asked that day as an input with its own pull-up, the pin reads low where a bare pin reads high, as a transistor's base makes it (see "Hands-free", "The busy light") |
| 27, 28 | GPIO0, GPIO1 | No wire. The Pi keeps them for add-on boards (their ID chip) | Always |
| 35 | GPIO19 | The amplifier, LRC | Seen in the photo, and heard that day |
| 38 | GPIO20 | No wire. The sound driver's (I2S data in) | Read on 2026-12-23: `PCM_DIN` |
| 40 | GPIO21 | The amplifier, DIN | Seen in the photo, and heard that day |

- The other 23 have nothing on them: 8, 10, 11, 13, 15, 16, 17, 19 to 21,
  23 to 26, 29 to 34, 36, 37 and 39. Of those, 17 is 3.3 V and 20, 25,
  30, 34 and 39 are grounds. Until the photo the notes had the light's
  ground on pin 20 and, "not confirmed", the supply's ground on 14 and 30.
  Four of the 23, pins 11, 13, 15 and 17, are named by a plan for an RGB
  LED that is not built (`docs/rgb-led-plan.md`, saved at the owner's
  word on 2027-01-01).
- Pin 22, since 2026-12-28: the busy light's, a red LED the owner asked
  for that day (see "Hands-free", "The busy light"). The code drives
  GPIO25 from that day on; no wire was on the pin yet, so the picture
  drew it as a ring (planned), the only one. With it, in the same
  commit: the row above, the picture (pin 22 a ring in the lights'
  green, the legend's and pin 18's words, the last footnote) and the
  README's words. Once the code has run there, `pinctrl get 25` says
  `op`, an output, as it does of the listening light's pin.
- Pin 22, wired: the owner on 2026-12-29, "The red LED is wired, try it
  out". The wire was not seen (the photo is of 2026-12-24) and which
  resistor went in was not told; what the Pi itself could be asked is in
  "The busy light" (the pin answers as a transistor's base does, and the
  owner saw the lamp lit). With it, in the same commit: the row above
  and those of pins 4 and 6, the picture (pin 22 a full disc, no ring
  left; the legend's line, the words of pins 4 and 6, the line under the
  title, the second footnote and a new one before the last, for which
  the picture grew by 18 to 1,164 high) and the README's words.
- Pin 15 (GPIO22) has no wire and is an output, low, since 07:47 on
  2026-12-29, until the Pi next starts: the robot set it with its shell
  in a conversation of the owner's, taking the header's pin number for
  the GPIO number (see "The busy light", the point of that day). Left
  as it is.
- Seen in the owner's photo on 2026-12-24, taken from above after the
  Pi 4 had taken the 3 A+'s place (see the first point of this file). The
  photo is the owner's and is not in the repo.
  - How it was read. The USB ports are on the left in it and the header
    runs along the board's lower edge, so pin 1 is the upper right pin:
    the upper row is the odd pins, the lower row, at the edge, the even
    ones, and pins 39 and 40 are at the left, by the four PoE pins. The
    header was cut out of the photo and enlarged. A pin with nothing on
    it shows its bright tip: 28 tips are to be counted, and of the twelve
    pins without one, eight have a wire and four are under a wire or a
    leaning plug (20, 36, 37 and 39). The columns were counted from the
    SD card's end, where pin 1's tip is the last of its row, and held
    against the length of the header (twenty of them between the two
    mounting holes).
  - Pin 2: a thin red lead that ends in a red hook clip, clipped to the
    bench supply's red lead, whose end is taped to the breadboard's edge.
    Its plug sits on the pin at a slant, pulled by the lead.
  - Pin 9: the same kind of lead, dark, with a black hook clip on the
    supply's black lead. It is the fifth pin of the odd row, with pin 7's
    tip showing on one side of it and pin 11's on the other.
  - Pins 4 and 6: a purple and a grey wire, side by side, to the upper
    two rails of the lower breadboard, the purple in the row by the red
    line, the grey in the row by the blue one. From those rails two short
    jumpers go to the amplifier's end of the board (Vin and GND are the
    two pins at that end), and a resistor goes to the LED. Two more
    jumpers, at the board's other end, join the upper rails to the lower
    pair.
  - Pins 12, 35 and 40: orange, yellow and red, to the three sockets in
    front of the amplifier's BCLK, LRC and DIN.
  - Pin 18: teal, to the breadboard beside the transistor.
  - Pin 20 is under that wire. No second wire leaves the header there,
    and the transistor's emitter has a short jumper to the breadboard's
    lower rails: the light's ground is the rail's, so pin 6's, as far as
    a photo says. The owner was not asked.
  - Pins 1, 3, 5 and 7 show their tips: no servo board is wired. So do
    14 and 30.
  - The Pi's power socket and its two HDMI sockets are empty. One cable
    is in a USB socket: the webcam's.
  - What it settles: the supply feeds the Pi through the header, by one
    5 V pin and one ground pin and two thin leads with hook clips, where
    2026-12-16 had talked of two pins each way. Whether that is enough
    was measured the same day and it is (the first point of this file);
    one dip in the first seconds after the power came on is all that was
    seen.
  - What changed with it, in the same commit: this table, the picture
    (pins 2 and 9 the supply's, as discs; 14 and 30 no longer its; pin 20
    free; the servo board's ground planned on 14, pin 9 being taken) and
    the README's words.
- The bench supply. On 2026-12-16 a session told the owner how a bench
  supply would feed the Pi 4 through the header (see "State on
  2026-11-28"): one 5 V point for pins 2 and 4, which the amplifier and
  the light already have, and the ground to the free pins 14 and 30.
  Nothing was built that day. On 2026-12-21 the owner wrote of "My
  Benchtop Power supply at 5.1V as is used to power the Pi and the
  amplifier": so it feeds the Pi, and by which way (those pins, or the
  Pi's own power socket) no session had seen or been told. Until
  2026-12-24 the picture drew 14 and 30 with a dashed ring and said "not
  confirmed", and pins 2 and 4 kept their first owner's colour and named
  the supply in their words. The owner was asked in the reply that day;
  the photo of 2026-12-24 settled it (the point above): pins 2 and 9.
- Pin 38. The amplifier has no wire on it, and the notes of 2026-12-15
  read GPIO18, 19 and 21 alone (see "Sound"). The kernel gives the I2S
  driver all four: in Raspberry Pi's kernel source (branch `rpi-6.12.y`,
  read on 2026-12-21) the group `i2s_pins` is `brcm,pins = <18 19 20 21>`
  at ALT0 and is what `&i2s` takes, for the Pi 4 (`bcm2711-rpi-ds.dtsi`)
  and in the 3 B+'s file alike. The Pi's own kernel is a later one, and
  the pin was not read until 2026-12-23: `pinctrl get 20` on the Pi (the
  3 A+) says `a0`, `PCM_DIN`. The driver holds it, as the picture had
  counted it from the start.
- The pins' names are Raspberry Pi's: its documentation's table ("40-pin
  GPIO header", "Pin functions") was read on 2026-12-21, and all forty
  agree with what these notes say of twenty of them. From the same page:
  GPIO0 and GPIO1 are "reserved for use with Hardware Attached on Top
  (HAT) boards"; GPIO2 and GPIO3 have "fixed 1.8 kOhm" pull-ups to 3.3 V,
  so I2C needs none added (the servo board brings 10 kOhm of its own); a
  pin gives up to 16 mA; and pin 1 is "in the lower-left corner of the
  header", which fits a figure with the header along the board's top
  edge (as remembered: the figure itself was not looked at). The page
  names neither the SD card nor the USB ports there: that pins 1 and 2
  are at the SD card's end is from "Hands-free", where the owner's light
  was wired by it and works.
- How the picture is drawn. From above, the SD card's end up: pin 1 at
  the top left, odd pins left (the row away from the edge), even pins
  right (the row at the edge). It is the usual pinout's view, and the way
  "Hands-free" counts ("the 9th and 10th of the row at the board's edge,
  counted from the SD card's end"). A mirrored picture would put the
  servo board's VCC on 5 V: the small board at its top left, the two
  captions (the SD card's end, the USB ports' end) and the square pad of
  pin 1 are there against that.
  - The colour says who has a pin; the pad's style says how sure: a full
    disc is wired, a ring planned, a dashed ring not confirmed. Grey is no
    wire and not free. The two 5 V pins wear a red "5V", and red is used
    for nothing else.
  - The four colours are from the palette of the session's charting
    skill, chosen by its checker and not by eye: of the 70 ways to take
    four of its eight, 11 keep every pair apart for colour-blind readers,
    and the one taken (magenta, green, violet, yellow) does so by the
    widest margin and has no red. Every taken pin also says in words
    whose it is, so a print in grey reads the same.
  - It is a text file, kept by hand since it was made: one `<g class="pin
    ...">` a pin, and its head comment says what to change. The script
    that first drew it worked out the places, checked that every text
    fits with a tenth to spare, and was not kept. It was looked at as a
    browser draws it (headless Edge), in colour, in grey and at the
    README's width.
  - `tests/test_header_picture.py` (10 tests, on every machine) holds it
    to all forty pins under Raspberry Pi's names, each in its row and
    column, pin 1 at the top left, one owner a pin, and the pins the code
    itself uses drawn as theirs: the two lights' (`light.LISTENING` and,
    since 2026-12-28, `light.BUSY`), and GPIO2 and 3 for the head's bus. Fifteen slips made on purpose in copies (a pin gone, two
    numbers swapped, a pin in the wrong column, the light's pin drawn
    free) were each noticed. What is wired where it cannot test.
- A pin that is taken, freed, or wired at last: the picture, the table
  above and the README's words change in the same commit (the rule is in
  `CLAUDE.md`, "Conventions").
- Read on the Pi on 2026-12-23, the 3 A+, with I2C off and the watch on:
  `pinctrl get 2,3,4,18,19,20,21,24`, which says what the kernel has made
  of the pins named here and changes nothing.
  - GPIO2 and GPIO3 (pins 3 and 5): `ip`, plain inputs, both high by the
    board's own pull-ups. They become the bus's two wires when I2C is
    switched on (see "The head").
  - GPIO4 (pin 7): `op`, an output, high. The amplifier's driver has it,
    wire or no wire.
  - GPIO18, 19, 20 and 21 (pins 12, 35, 38 and 40): all four `a0`, as
    `PCM_CLK`, `PCM_FS`, `PCM_DIN` and `PCM_DOUT`. So pin 38 is the sound
    driver's on the Pi's own kernel too.
  - GPIO24 (pin 18): `op`, an output, low: the listening light, off, with
    no ear listening.
  - All eight agree with the table and the picture, and nothing in either
    had to change but what they say of pin 38. What no command can ask is
    as before: the pins with a wire and no GPIO (5 V, 3.3 V, the grounds),
    and so how the bench supply feeds the Pi.
- Read again on 2026-12-24, after I2C was switched on at the owner's word
  (see "The head", "I2C switched on, 2026-12-24"): `pinctrl get 2,3` says
  `a0` for both, `SDA1` and `SCL1`, both high. For the kernel pins 3 and
  5 are the bus's two wires from that day. No servo board answered on
  them, so the table keeps its "planned, not wired" for the board's four
  pins and the picture its four rings: a pin changes there when it is
  wired, not when the kernel is told what it is for.
- The servo board's four wires, on the evening of 2026-12-24. The owner
  soldered the board's pins, was told the wiring in a reply (VCC to pin
  1, SDA to 3, SCL to 5, GND to 14) and wrote "done 4", the reply's
  fourth step. At 21:45 `head.sh check` found the board at 0x40 on bus 1
  (see "The head", "The board wired, and its first answer").
  - What that shows: SDA and SCL are on pins 3 and 5, since bus 1 is on
    no other pins, and the chip has power and a ground in common with
    the Pi.
  - What it does not show, and no command can ask: that VCC is on pin 1
    and not on pin 17, the other 3.3 V pin, and which ground pin has the
    board's GND. Those two rows rest on the owner's word and on the
    reply's table. No photo was taken.
  - With it, in the same commit: the table's four rows, the picture
    (the four rings became full discs with white numbers, the legend's
    entry a disc, the red-edged box and a footnote reworded, the sheet
    18 px longer for the footnote) and the README's words. No pin has a
    ring now.

## Planned: running from a battery

Thought about by the owner on 2026-12-04, NOT built, nothing bought (the
adjustable module below apart, which the owner may have) and nothing
tried. What is suggested here was suggested by a session and is not the
owner's decision until the owner says so. The figures are typical ones from the parts' documentation,
not measured on this Pi. The supply the Pi runs from since at least
2026-12-24 is the owner's bench supply at 5.1 V, through the header's
pins 2 and 9 (see "The header's pins"). It goes together with the
amplifier, built on 2026-12-15 and fed from the Pi's 5V pin 4 by the
breadboard's rail (see "Sound", its section "The amplifier on the GPIO
pins and one speaker").

- What there is to feed: the Pi, the webcam and the amplifier.
  About 5 W on average and peaks of about 12 W: the Pi up to about 1 A at
  5 V with all cores busy, the webcam 0.3 to 0.5 A, the amplifier 0.1 to
  0.2 A for loud speech and 0.7 to 0.8 A at the very worst.
- The 5V pins of the Pi's header are no output of the Pi's: they are a tap
  on the wire from the supply. What is fed in there does NOT pass the Pi's
  input protection, so a wrong voltage on them destroys the Pi.
- The owner's idea: one battery, and step-down modules ("DC-DC Adjustable
  Step-Down Module 5A 75W") that feed the Pi and the amplifier separately.
- What the owner said in the course of that day: the robot is to get
  wheels, so motors ARE to come (none is chosen, and nothing in the code
  knows a motor). A Starlink Mini was thought of and dropped: the owner's
  Wi-Fi reaches outdoors.
- The battery suggested for that: a 12.8 V LiFePO4 battery of about 12 Ah
  with a protection board (BMS) built in, of the kind sold in the case of
  a sealed lead-acid battery as its replacement. About 150 Wh and 1.5 kg.
  - What it should give, with motors ASSUMED (a robot of 3 to 6 kg, two
    geared 12 V motors of 0.5 to 1.5 A each while driving): about a day
    standing, listening and talking (5 W), 3 to 5 hours driving without a
    stop (25 to 45 W), 10 to 12 hours with a fifth of the time driving.
  - Four cells in a row: 14.6 V full, about 10 V empty, near 13 V for most
    of the way. So a voltmeter says little about what is left: a meter
    that counts the current (a shunt with a display) does.
  - 12.8 V suits common 12 V motors as it is. The motors are fed from the
    battery through their driver, after the fuse, never from the Pi's
    5 V. When they start and the battery's voltage drops, a step-down
    module still gives its 5 V: that is what a 12 V battery has over a
    shared 5 V source.
  - The BMS's limit matters more than the capacity. Motors take several
    times their running current when they start, turn round or are held:
    two could ask for 10 to 20 A for a moment, and a BMS that is asked
    for more than it allows cuts everything, the Pi too. On the listing:
    "built-in BMS", and a continuous discharge current of 15 to 20 A at
    least (small packs often allow less, which speaks against 7 Ah).
  - What comes with a power station and not with a battery: a charger for
    LiFePO4 (14.4 to 14.6 V; one for lead-acid only with a lithium mode;
    no charging below 0 degrees), a fuse of 15 to 20 A in the positive
    lead near the battery, the switch, the modules, and the meter.
  - Weight goes with energy, about 1 kg per 100 Wh, whatever the form: a
    battery is lighter than a power station by holding less.
  - No shop's listing was read for this: sizes and limits are to be
    checked on the one that is bought.
  - A real one, read on 2026-12-08 from the owner's photos of a shelf at
    Jaycar and of the label (nothing bought): Powertech "12.8V 12Ah
    Lithium Deep-Cycle Battery" (SB2211), $149. On its label: cut-off
    9.2 V, discharge current 12 A, peak 20 A for 5 seconds, 0 to 45
    degrees, charging CC/CV at 14.6 V. So 12 A continuously, under the
    15 to 20 A asked for above, with a peak that covers motors starting.
    Told to the owner: suitable, the electronics take 1 to 1.5 A of it,
    and the motors are then to be chosen to fit (a stall current of
    about 5 A each or less, or a driver that limits the current), with
    a 15 A fuse. Beside it on the shelf: 7 Ah ($79.95), 18 Ah, 25 Ah
    ($269), 50 Ah ($329; 50 A, peak 75 A) and 100 Ah, and 6.4 V ones
    that are of no use here. No charger is in the box.
  - The 18 Ah one's label, from a further photo the same day (SB2212;
    its price was cut off in the photo, beginning "$1"): discharge
    current 18 A, peak 30 A for 5 seconds, the rest as on the 12 Ah
    one. About 230 Wh. It meets the 15 to 20 A asked for above with no
    condition on the motors, and was named to the owner as the better
    of the two if its size and weight suit (neither was read: on the
    shelf its box is clearly larger than the 12 Ah one's).
- What was considered and set aside:
  - A bare hobby LiPo (three cells, 11.1 V, 2,200 to 5,000 mAh). It has no
    protection of its own: below about 3 V a cell it is damaged for good
    and nothing stops it getting there, it needs a balance charger, and a
    short circuit can start a fire. With one: a low-voltage alarm on its
    balance plug and a fuse in its lead.
  - A USB power bank (5 V, 3 A, 10,000 mAh for 5 to 6 hours): the least
    work with no motors, and of no use to motors.
  - A power station (the owner named Bluetti's AC70P, 864 Wh; its figures
    as remembered, not looked up). More than enough: days for the
    electronics, and its 5 V USB ports could feed the Pi and the amplifier
    with no module at all. But about 10 kg, which makes the robot a rover
    of 15 to 20 kg; its 12 V socket gives 10 A, which motors for that
    weight may exceed; and such stations switch an output off when little
    is drawn from it (a setting, to be off). It made sense with the
    Starlink Mini (25 to 40 W, 12 to 48 V), which is no longer planned.
- A board with more USB ports: a Pi 4 with 4 GB was suggested when the
  owner asked. Since 2026-12-07 the robot runs on one (see the top of
  this file); what follows is as it was written before that.
  - Power, as published: the 3 A+ about 1.5 W idle and 4 W busy, a Pi 4
    about 3 W and 6 to 7 W (its supply: 3 A), a Pi 5 about 3 W and 8 to
    12 W (5 A). On the 12 Ah battery that is about 20 hours standing in
    place of a day; driving, the motors count.
  - What it would bring: memory, which is what limits this Pi (see the
    top of this file), and four USB ports. The header and its I2S pins are
    the same, so the amplifier's wiring holds. The SD card should move as
    it did before (see above), and the Pi gets another address.
  - What it would need: a 5 V module that really gives 3 A, cooling (it
    runs warmer, and the 3 A+ already reaches its soft limit), and
    another screen cable (its sockets are micro-HDMI).
  - Short of that: a small USB hub on the 3 A+ gives ports and no memory.
  - A Pi 5 was asked about as well. The Pololu module below would feed
    one, with this to mind (from memory of Raspberry Pi's documentation,
    to be checked there): a Pi 5 allows itself 5 A only when a USB-C
    supply announces that much, which a plain module cannot. Otherwise it
    takes the supply for one of 3 A, gives its USB ports 0.6 A between
    them and shows a warning, until a setting says otherwise
    (`usb_max_current_enable=1` in `config.txt`). At its full 5 A the
    module is at its typical limit, which this robot's load (the webcam,
    perhaps a Wi-Fi adapter) does not come near. At 4 to 5 A thin or long
    wires lose enough for under-voltage: a short USB-C lead or thick
    wires, not the header through thin leads. The suggestion stayed the
    Pi 4: the thinking is done elsewhere, so a Pi 5's speed would lie
    idle, for more power, more heat (it wants a fan) and the above.
  - The Wi-Fi's far end is the Pi: its aerial is on the board, low down
    and beside motors, on a Pi 4 as on the 3 A+. If the reach
    disappoints, a USB Wi-Fi adapter with an aerial of its own is the
    usual cure, and it needs a port. Out of reach the robot can neither
    think, hear nor speak: try the reach before it drives off.
- The two step-down modules:
  - One each for the Pi and the amplifier is a good idea: the amplifier's
    peaks then cannot pull the Pi's voltage down, which was the one real
    risk of feeding the amplifier from the Pi's 5V pins.
  - For the Pi, a module with a FIXED output of 5 V, not an adjustable
    one: the screw of an adjustable one can give 12 V and more, and one
    slip destroys the Pi.
  - The one suggested: Pololu's "5V, 5A Step-Down Voltage Regulator
    D24V50F5", at Core Electronics for $49.95 with GST (its page as a
    search showed it on 2026-12-04; whether it was in stock was not
    looked at). Fixed 5 V, 6 to 38 V in, 5 A continuously as a typical
    figure, about 18 by 20 mm, protected against a battery connected the
    wrong way round, a short circuit, heat and too low a voltage. Its
    page warns that it can get hot enough to burn; at the Pi's 1.5 to 2 A
    it is far from that. A bare board: its wires are soldered on.
    Pololu's D36V50F5 (5 V, 5.5 A) is there as well and would do.
  - For a Pi 4 it has room to spare (3 A wanted, 1.5 to 2 A drawn with
    the webcam). The owner read its page on 2026-12-04: "a typical
    continuous output current of up to 5 A", efficiencies of 85% to 95%,
    and "an optional shutdown pin" that puts it into a state drawing "a
    few hundred microamps". That pin could be the Pi's switch: a small
    switch that carries next to no current, in place of a heavy one in
    the Pi's supply. It switches the Pi's 5 V only: the motors and the
    amplifier stay on the battery, and the module still draws its
    trickle, so the switch at the battery is needed all the same.
  - The owner's adjustable module, by the specifications the owner gave:
    built on the XL4015, 4 to 38 V in, 1.25 to 36 V out, "0.16-5A",
    "75W", 62 by 26 by 12 mm, and it needs 3 V between input and output
    to limit the current reliably. They say nothing of what it gives
    continuously or of cooling. The 5 A is the chip's limit; about 3 A
    without more cooling is an estimate for boards of this kind, and the
    75 W is for high output voltages (5 V and 5 A are 25 W).
  - It limits the current as well, so it has TWO screws. The limit works
    by lowering the voltage: set too low, the Pi would fail whenever it
    is busy, and it would look like a fault in the software. That screw
    goes to its highest.
  - Where that module is enough: the amplifier (under 1 A) with room to
    spare, the 3 A+ with the webcam (1 to 1.5 A), and a Pi 4 with the
    webcam (1.5 to 2 A, up to 3 A with more on its USB ports) with a small
    heatsink stuck on the chip. The suggestion stands all the same: this
    module for the amplifier, the fixed one for the Pi.
  - An adjustable one that feeds the Pi: the voltage set to 5.1 V with a
    multimeter BEFORE anything is connected, the current's screw at its
    highest and tried with a load, both screws then fixed with a drop of
    glue. The amplifier's limit is 5.5 V, so the same goes there.
  - As remembered of such boards, not from the specifications: they
    measure the current in the negative line, so with two of them on one
    battery and the ground wire between the Pi and the amplifier, what
    they take for the current is off. With both limits at their highest
    that does no harm.
  - 5.0 V or 5.1 V: the Pi takes 5 V within 5% (4.75 to 5.25 V) and warns
    of under-voltage at about 4.63 V. The official supplies give 5.1 V
    to make up for what their cable and plug lose, and a module a few
    centimetres away loses next to nothing, so a fixed 5.0 V is enough.
    What counts is the voltage at the Pi's pins under load: wire of
    22 AWG or thicker, short and soldered (20 cm of it loses about 0.04 V
    at 2 A), both 5V pins and two GND pins when it goes through the
    header, and no thin push-on jumper leads for power (one can lose 0.1
    to 0.2 V at 2 A). Pololu's page gives its 5 V "with 4% accuracy"
    (4.8 to 5.2 V; read on 2026-12-28): measure it once.
  - The two supplies must share a ground, or the three I2S wires between
    the Pi and the amplifier have nothing in common to be measured
    against. On one battery they do; a GND wire from the Pi to the
    amplifier stays in all the same.
- What goes where, as suggested when the owner asked whether two of the
  Pololu modules could feed the Pi 4 and the motors:

  ```
  12.8 V battery -- fuse -- main switch -+- Pololu 5 V / 5 A ---- the Pi (and its USB devices)
                                         |
                                         +- motor driver ------- 12 V motors (no module)
                                         |
                                         +- a second 5 V module - amplifier, servos, 5 V sensors
  ```

  - All grounds meet at the battery's negative pole.
  - The Pi has a module to itself: its supply is the one that must stay
    clean.
  - 12 V motors get NO module. One that starts or is held takes several
    times its running current; a module asked for that protects itself
    and lets its voltage drop, so the motors falter just when they need
    the most. The battery has no such limit short of its BMS, and
    nothing is lost in converting. Small motors of 5 to 6 V and hobby
    servos are the exception: they can have a 5 V module.
  - The second 5 V module: the owner's XL4015 one is enough for the
    amplifier; a second Pololu is the better one if servos or other 5 V
    loads come. Two small servos did come into the plan the same day, for
    a head, and the XL4015 module is enough for them and the amplifier
    together (see "The head").
  - More than one battery: side by side (more capacity and current) is
    usually fine with two of the same kind at the same charge, if the
    maker allows it, each having its own BMS. One after the other
    (25.6 V) suits the modules (up to 38 V) and rules out 12 V motors.
- First on a bench supply: the owner will stand a variable laboratory
  power supply in for the battery while testing (said on 2026-12-04).
  - About 13 V, where such a battery is for most of its charge.
  - New wiring is first powered with the supply's current limit low (0.3
    to 0.5 A): a short circuit or a wire the wrong way round then harms
    nothing.
  - Each module's output is measured BEFORE its load is connected (5.0 V
    at the Pololu, 5.1 V set on the adjustable one).
  - Then the limit goes well above the load (2 to 3 A for the Pi and the
    amplifier). A limit that is too low lowers the voltage at a peak and
    the Pi fails, as with the module's own limit above.
  - Once all works: 10 V and 14.6 V as well, the two ends of the
    battery's range.
  - The supply's display turns the estimates of this section into
    measurements: the current while the robot waits, talks loudly and
    later drives. They size the battery and the fuse, and they belong
    here when they are taken. `vcgencmd get_throttled` after a busy
    spell says whether the 5 V ever dipped.
  - Where a bench supply is not a battery, once there are motors: one of
    3 to 5 A reaches its limit when motors start and its voltage drops,
    where a battery gives 15 to 20 A for a moment, so motors may seem
    weaker on the bench than they will be. And a motor that slows down
    pushes current back: a battery takes it, most bench supplies cannot,
    and the voltage can rise for a moment (little with small motors:
    watch the display the first time).
  - The fuse stays in on the bench: the wiring that is tested is then
    the wiring that will run.
- The owner's question of 2026-12-28, with nothing of this built: "Can I
  use the Pololu 5V, 5A Step-Down Voltage Regulator D24V50F5 between my
  Benchtop power supply and the robot, even though the benchtop supplies
  5.1V (will that be a problem for the Pi?)". Told: not with the supply
  at 5.1 V, and yes with it turned up.
  - Pololu's page, read that day: 6 to 38 V in. The module needs more at
    its input than it gives, "from around 700 mV to around 1.5 V", more
    as the load rises. It switches off when its input is too low, at a
    voltage the page does not give, and takes 0.7 mA with no load.
  - So with 5.1 V in it gives about 4.4 V at the most, or nothing. That
    is under the Pi's warning (about 4.63 V): no harm to the Pi, and no
    use. The same was said of the owner's adjustable module and the
    servos (see "The head", "The servos' power, from the bench supply").
  - With the supply at about 13 V (the point above) it does what it is
    for, and a slip of the supply's knob then no longer reaches the Pi.
    Before the supply is turned up, EVERYTHING that is on its 5.1 V
    moves to the module's output: the Pi's two leads (pins 2 and 9) and
    the servo board's own pair, which goes to the supply's terminals.
    The amplifier follows the Pi, by pin 4. A lead left on the supply
    then has 13 V, which destroys the Pi (its header has no protection)
    or the servos (6 V at the most).
  - One module carries all of it: about 4 A at the very worst, 1 to
    1.5 A as a rule. The servo board keeps a pair of wires of its own,
    now from the module's output. The other way is the one of "What
    goes where": the owner's adjustable module for the servos and the
    amplifier, set to 5.1 V first.
  - The supply's display then shows less current than the robot takes:
    at 13 V a little under half of the current at 5 V (the power is the
    same, less what the module loses). A limit of 2 A there covers the
    4 A.
  - Whether the owner has the module is not in these notes.
- What a battery changes for the robot:
  - A switch in the battery's lead is needed. A spoken "bye" or "shut
    down" powers the Pi off, and it stays off until its power is taken
    away and given back (see "Hands-free"): the switch does that.
  - A Pi that has powered off still draws a little. Left connected for
    days it would empty a pack without protection below its safe voltage:
    it is switched off at the battery.
  - A battery that runs empty cuts the power with no warning, which can
    damage what is on the SD card (its backup: see above). The Pi cannot
    measure the battery by itself, so the warning is the alarm or the
    protection board, not the robot. Nothing in the code knows about a
    battery.
- When it is built: this section becomes what was done and measured
  (`vcgencmd get_throttled` under load says whether the voltage held: bit
  0 and bit 16 are under-voltage, now and since the start).
