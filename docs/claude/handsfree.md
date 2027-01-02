# Hands-free

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

- Since 2026-11-24, at the owner's request ("build hands-free properly"):
  while the robot waits for a message it listens for a spoken one, and what
  was said is the reply. Typing still works. Off unless asked for:
  `--hands-free` in the chat (`chat.sh --hands-free`), the Hands-free box
  in the interface (Alt+H, kept in `tui_state.json`, and it can be ticked
  and cleared while the robot waits).
- It is not a tool and the model does not know of it: a spoken message
  reaches the agent as the reply to `Console.ask`, like a typed one. So
  every wait listens (the first message, the next one in a conversation,
  the answer to `user_prompt`), and the end words work when spoken:
  `convo_end_word` takes "Bye." for "bye" (and "Shutdown." for "shut
  down"). The line shown and saved is
  `you> (heard) ...`; the model gets the words without the mark.
- Since 2027-01-02 a spoken message can come with what the ear made of the
  voice that said it: whose it was taken for, and how it was spoken. The
  ear of a run that is told of voices (`Ear(voices=...)`) has that worked
  out beside the request for the words and hands both over together
  (`handsfree.Said`); the model gets it as a line of the program's in
  front of the words, and the screen and the record as an indented note
  under `you> (heard) ...`. The words themselves, and how an end word is
  known, are as they were. All of it is in "Voices" (`voices.md`).
- Only one conversation listens at a time, since 2026-12-27, at the
  owner's word (the whole of it is in "The watch", "The conversation
  with whoever comes into view"). A conversation with Hands-free on as it
  starts holds a lock for it to its end (`robot/single.py`), and a second
  one does not begin. For the rest, `Console._open_ear` asks the run's
  locks before it opens the microphone (`ear_gate`, set by `robot.main`
  and by the interface's `Runner` for the run): a run whose box is ticked
  later, or a single task that asks something, listens only while no
  other conversation does, and is otherwise told once to type. A
  conversation that listens also says so in its run's record
  (`listening`, `Agent._listens`), which the watch reads.
- `handsfree.Segmenter` is the part that decides what is speech, a tenth
  of a second (3,200 bytes) at a time, and has no microphone in it:
  - A chunk's level is the RMS of its samples around their own average, so
    a steady offset counts as nothing.
  - The first ten chunks are not looked at. Measured on the Pi from a cold
    start: 7,100 and 2,500 (the thump described under "Sound"), then 600
    to 1,300 for seven tenths, in a room that was at 300; it goes on
    sinking for seconds, to about 270.
  - `floor` is the room's own level. The first chunk looked at sets it;
    below it, it follows down fast (0.7 of the old, 0.3 of the new),
    between it and the start level slowly up (0.98 and 0.02). Speech
    starts when 3 of the last 4 chunks are above `max(2.5 x floor, floor
    + 300)`, and ends after 15 chunks in a row below `max(1.6 x floor,
    floor + 150)`. What is cut out is half a second from before the start,
    the speech, and three tenths of the pause; a minute at most; fewer
    than three loud chunks in all is a click and is dropped.
  - Those figures come from one measurement: the speakers' speech was
    1,000 to 4,800 at the microphone, mostly 1,500 to 2,300, and the gaps
    between its sentences, four to five tenths long, went down to the
    room's 270 to 450. The owner's own voice at the microphone was not
    measured: if it is not picked up, the two `max(...)` lines are where
    to look.
  - `not_speech()` is called when a cut-out piece came back without words:
    the floor is raised to half that piece's typical level, so the same
    noise does not start another piece at once.
- `handsfree.Ear` runs `arecord` with no length on a thread of its own
  (the same command as hearing's otherwise), feeds the segmenter, has each
  piece transcribed with `hearing.transcribe`, and holds the words for
  `take()`. `state` is `listening`, `hearing` or `working`, and since
  2026-12-10 `reopening` while it waits to start a recorder again.
  `problem` is set when it stops by itself (no key, no microphone,
  `arecord` ended: "Device or resource busy" when something else has the
  microphone), and `trouble` when one transcription failed and it goes on
  listening. Since 2026-12-10 a recorder that ends by itself, or a
  microphone not found as the wait begins, is first tried again five
  times, 3 s apart, and `problem` comes only after the last try; `note`
  says, once, that one came back (see "A recorder that ends by itself").
  `stop()` kills the recorder; words that arrive after that are dropped.
- The microphone is open only during the wait. The robot's own `speak`
  and `microphone_listen` run between waits, on the same thread that then
  opens the ear, so the robot neither hears itself nor fights itself for
  the microphone. Two interfaces that are both hands-free do: the second
  one's recorder fails and it says so (since 2026-12-10 after its five
  tries, some 15 s; it gets the microphone instead if the first lets go
  of it in that time).
- The two places that wait:
  - The interface: `UiConsole._read_reply` looks at the reply queue and at
    the ear every tenth of a second, opens and closes the ear as the box
    changes, and posts an `("ear", state)` event when the state changes,
    which the bottom line shows (`EAR_NOTICES`).
  - The chat: `Console._type_or_speak` waits with `select` on the keyboard
    and looks at the ear. readline's `input()` is not used while
    hands-free is on, because a voice cannot wake it: the line is edited
    by the terminal itself, so there is no history and no arrow keys
    there. What was half typed when a voice came is thrown away
    (`tcflush`). Piped and headless runs never listen.
- Who listens and who does not, as asked on 2026-11-28. The chat only
  with `--hands-free` at a terminal (`console.hands_free = args.hands_free
  and console.tty`): naming a hands-free instruction with `chat.sh -l`
  does not make it listen, because the box is the interface's and not the
  instruction's. A child run never listens. An interface listens when its
  box is ticked, and the box is in that copy's state file: so a headless
  interface under a name of its own (`h1`, ...) starts with it off, and
  one started as `--session 1 --headless` would take the first
  interface's box, which is ticked on the Pi.
- A warning is shown once per kind of trouble (`Console._ear_trouble`),
  not at every prompt, and one failed start is not tried again within the
  same wait. Since 2026-12-10 a start fails only where hearing cannot
  work at all (no recorder program, no key); a microphone that cannot be
  opened is tried again by the ear's own thread (see "A recorder that
  ends by itself"), and the console shows its note or its problem in the
  same way: "Hands-free: the microphone stopped (...) and was opened
  again." or "Hands-free has stopped listening: ... Type instead."
- The interface's bottom row has six boxes now, which do not fit in 72
  columns: `MainWindow.layout` gives them a second row there and the
  output pane one row less.
- Cost: only what is cut out is sent. In the first real test 9.6 seconds
  of sound were uploaded in 40 seconds of listening, with two messages
  spoken; a quiet room uploads nothing.
- Tried for real on the Pi, a session being unable to speak: xAI's voice
  `rex` said the "person's" lines through the speakers.
  - The ear alone, in a scratch copy: two messages eleven seconds apart
    were each handed over 1.3 to 1.9 seconds after the speakers fell
    silent, word for word, the full stop in the middle of each not
    splitting it, and nothing was sent in the 20 quiet seconds after.
  - The interface, in a tmux of the check's own (`zz-ui`, `--session zzt`,
    its `tui_state_zzt.json` written beforehand with the box ticked, an
    instruction `ZZ Talk` on Haiku, `HOME` a scratch folder): a spoken
    first message, the answer spoken by the robot (the owner's
    `robot-identity` skill has it speak its replies), listening again, and
    a spoken "Bye." ending the run. $0.0004.
  - The chat, in a tmux of its own (`zz-chat`): two spoken messages, one
    typed while it listened, each answered aloud, and "Bye." $0.0032.
  - The check's script waited for the listening prompt AND for `pgrep -x
    arecord` before the speakers spoke, then 1.5 seconds more for the
    lead-in.
  - Two mistakes in those scripts, for the next one: a helper that calls
    `robot.speaking` outside the program must load the `.env` itself, and
    `ls` on the Pi sorts `x_2.wav` BEFORE `x.wav` (its locale ignores the
    punctuation), so files to be played in order need names that say so.
  - In the first, failed try the speakers said nothing, and the interface
    still took a message from the room and ran with it. Whose voice that
    was is not known. Hands-free hears whoever speaks: a radio or a
    second person in the room can send a message.
- A conversation ended by a SPOKEN end word (any of the four, five since
  2026-12-10) gets a goodbye first, and after a spoken "bye" or "shut
  down" the Pi is powered off as well (further down). The goodbye is at the
  owner's request. Until 2026-12-07 it was a fixed sentence in the owner's
  words (`agent.FAREWELL`): "I am ending this conversation now. Goodbye,
  till we meet again."
  - Since 2026-12-07 the robot chooses the words itself, at the owner's
    request ("I would like the robot to decide for itself what to say
    while still expressing the same sentiment", and "whenever that
    occurs": both goodbyes). `Agent._own_farewell` makes one more call IN
    the conversation: a user message (`agent.FAREWELL_REQUEST`, or
    `FAREWELL_REQUEST_POWER_OFF` after "bye") names the word that was
    said, asks for one or two short sentences that express the owner's
    sentence, as plain text, and says "call no tool: the program speaks
    your reply aloud for you". The reply streams as a `robot>` line like
    any other and the program speaks it. The two requests were written by
    a session and shown to the owner afterwards: model-facing text, to be
    changed with care.
  - Why in the conversation and not a call of its own: the run's system
    prompt and tool list go out unchanged, so the robot answers as itself
    (its identity skill, a named system prompt, its memory, what was just
    talked about) and the prompt cache is read (the two checks below read
    18,556 and 25,569 tokens from it and wrote 141 and 166). No
    `tool_choice` is sent: `build_request` is as it was, and a change of
    `tool_choice` would have the conversation's messages read uncached.
  - The request and the goodbye are in the history, so in the saved chat;
    the call is on the run's cost like any other. The goodbye is in the
    transcript, so the memory's keeper reads it.
  - The fixed sentences are still there, for when the robot's own words
    cannot be had. A call that fails: a warning ("The robot could not
    choose its own goodbye: ...") and the fixed sentence. A reply that
    calls a tool (the tool is NOT run), has no text, was cut off or
    refused: the fixed sentence, with no warning. In each of these the
    request is taken out of the history again. STOP or Ctrl-C during the
    call: no goodbye at all, and the conversation ends. A spoken "bye"
    powers the Pi off in every one of these cases, as before.
  - What it costs: one call more, with the model's reasoning as the
    instruction has it. So the goodbye comes a few seconds after the word,
    where the fixed one came at once. Not timed.
  - Tried on the Pi on 2026-12-07 in a scratch copy, with the owner's two
    spoken instructions and NO sound: a script fed over stdin gave the
    person's side (one end word, marked as heard), `speaking.play` did
    nothing, `microphone_listen` was blocked and memory was switched off
    for the run. Both instructions tell the robot to say every reply with
    the `speak` tool, and both times it wrote plain text and called no
    tool. `HandsFreeChatAgent` on Haiku, "Stop." ($0.0029): "I'm ending
    our conversation now, so goodbye until we meet again."; `SelfChatPI`
    on Sonnet with its own system prompt, "Bye." ($0.0792, with the
    stand-in for the power-off, which was run): "Powering myself off now,
    Roman. Goodbye until we meet again. Do try to stay fabulous in my
    absence." Not tried: a goodbye through the real microphone and
    speakers, and the interface (its unit tests pass).
  - A mistake of that check: `SelfChatPI` begins by taking a photo, and
    `HOME` was not a scratch folder, so one photo went into the owner's
    `~/robot-photos`, and the camera was used without that having been
    said beforehand. A check that runs an instruction of the owner's reads
    its text first.
  - Both goodbyes ended "Good to have known you." until 2026-11-26, when
    the owner had that sentence changed. The checks written down below
    are from before 2026-12-07 and some from before that change: what
    they showed and heard is left as it was.
  - `Agent._say_farewell` speaks it with `speaking.say`, which plays from
    a file in the data folder's `tmp` and keeps nothing (unlike the
    `speak` tool). The fixed sentence costs xAI's price for 63 characters,
    a tenth of a cent.
  - `Console.last_reply_heard` is how the agent knows: both consoles set it
    with every reply. A typed end word, an empty reply and nobody being
    there end a conversation without the goodbye.
  - Only the conversation's own end (`_next_convo_message`). "exit" in
    answer to `user_prompt`, and an end word as the very first message of
    an instruction without text, end things silently as before.
  - Without a voice (no key, no `aplay`) it is shown and not spoken. A
    failure to speak is a warning; STOP cuts it short; the conversation
    ends either way.
  - After the goodbye the Pi is POWERED OFF, since 2026-11-25, at the
    owner's request and with no question asked ("with no user
    guardrail/prompt"). `_next_convo_message` sets `Agent.power_off`, and
    `Agent.run` calls `power.power_off` after `_end_run`, so the cost is
    logged and the chat saved first, and only when the run ended as
    "completed". `power.power_off` calls `os.sync()` and runs `sudo -n
    poweroff`; systemd's shutdown stops the interface and everything else
    in order and unmounts the card. That is the whole of "safely".
    `ROBOT_POWEROFF_COMMAND` names another command, for tests and checks.
  - The goodbye before a power-off is another sentence, the owner's too
    (`agent.FAREWELL_POWER_OFF`, since 2026-11-25): "I am powering myself
    off now. Goodbye, till we meet again." The three other spoken end
    words keep the first one. (Since 2026-12-07 it is what the robot is
    asked to express, and what is said when its own words fail.) Tried, with the wording of that day, with the same paid check and stand-in as
    below ($0.0022): `you> (heard) Bye.`, then `robot> I am powering
    myself off now. Good to have known you.`, the chat saved, the stand-in
    run. The owner then tried it for real after a restart of the Pi, with
    both sentences, and it worked.
  - Only the word "bye" (`agent.POWER_OFF_WORD`, since 2026-12-10
    `POWER_OFF_WORDS` with "shut down" beside it, see below), and only SPOKEN, at the
    conversation's own prompt: the owner narrowed it to that the same day
    ("ONLY work if I say the word bye (not write it!)"); for an hour it
    had been all four end words. A spoken "stop", "quit" or "exit" gets
    the goodbye and leaves the Pi on. So do a typed "bye", an empty reply,
    STOP, Quit, "exit" to `user_prompt` and a run that ends by itself. It
    is in the chat and in the interface. `convo_end_word` decides what
    counts as the word: "Bye.", "BYE!" and " bye " do, "bye for now" is
    an ordinary message.
  - Since 2026-12-10 "shut down" does the same, at the owner's word ("add
    'shut down' as a second power-off phrase"), after they had asked
    whether anything but "bye" shuts the Pi down cleanly by voice.
    `agent.POWER_OFF_WORDS` is ("bye", "shut down"), and "shut down" is a
    fifth end word (`console.CONVO_END_WORDS`): typed, it ends a
    conversation and nothing more, as a typed "bye" does.
    `convo_end_word` now ignores the spaces between words and takes
    "shutdown" and "shut-down" for it, since speech-to-text may write it
    either way; "shut down the music" stays an ordinary message. The
    request for the goodbye names the words ('has just said "shut down"
    out loud'), and the line before the power-off says "Powering the Pi
    off now: you said shut down." (`power.power_off` takes the word; it
    said "bye" whatever was said until then). 1,919 tests on the laptop
    (78 skipped) and in a scratch copy on the Pi (2 skipped), 7 of them
    new. Tried on the Pi without sound (0.08 cents): xAI's voice said
    "Shut down.", "Shut down!", "Shutdown." and "shut down" into files,
    and xAI's speech-to-text wrote each of them "Shut down.", which the
    new `convo_end_word` takes. The check with the speakers saying it to
    a hands-free chat, as for "bye", was not done: when it was about to
    start, a conversation the watch had started at 06:13 was listening,
    and the check stopped itself before anything was said, as it must.
    That conversation had the old code, to which "Shut down." is an
    ordinary message: one with the shell tool might run `sudo poweroff`
    itself.
  - Since 2026-12-28 the goodbye before a power-off always SAYS that the
    Pi is going off, at the owner's word: "after I say bye or "shut down"
    (i think) could you mention that you are powering down and not just
    finishing the conversation!". All of it is in `robot/agent.py`.
    - What had been said, read from the saved chats once the Pi was back
      (it was off when the owner asked): at 11:19 that morning, after
      "Bye", "Bye for now, eh! It's been a pleasure, and I'll say goodbye
      till we meet again."; on 2026-12-27 "I'm signing off"; on
      2026-12-26 "I'm switching myself off now".
    - Why. The robot's own `JustChat` memory held, under "Ending and
      power": 'I must stop saying "I'm powering myself off", "switching
      off" or "heading off to sleep"', and its diary of 2026-12-18 has "I
      wrongly said I was powering myself off, which I had resolved to
      stop saying". So the robot left it out on purpose, against the
      request, which had asked for it all along ("express this: you are
      powering yourself off now"). Where the resolve came from is in the
      diary too, read that afternoon: on 2026-12-13, 'When he said "Bye"
      I wrongly said I was powering myself off, which I am not', and
      twice in the days after, "which was only a figure of speech". The
      model that keeps the memory judges a goodbye by the chat's file,
      and that file never shows the power going: the request for the
      goodbye is not written into it, and the program's line "Powering
      the Pi off now" comes after the remembering. So the keeper took the
      sentence for a slip: six diary entries from 2026-12-13 to
      2026-12-26 call it a mistake, and three more record a goodbye
      "without claiming to power off". The memory is the owner's and was
      not changed that noon: the owner was told of the line, and had it
      corrected the same afternoon (the last point here). At noon only
      the lines about this were read, by a search for the words.
    - The request (`FAREWELL_REQUEST_POWER_OFF`) is therefore firmer in
      three ways. It says "the program powers the Pi off right after it,
      by itself: you are going off, whatever you do" (it was "and you are
      powered off right after it"). And it has a sentence more:
      'Whatever else you say, your reply must contain the words "powering
      off" or "shutting down", even if you remember resolving not to say
      such a thing: here it is true, and they must hear that you are
      going off, not only that the conversation is over.' The owner's own
      sentence in it is as it was. Model-facing text, written by the
      session and shown to the owner in the reply of that day, as the two
      requests were on 2026-12-07.
    - How the wordings did, on the Pi and without sound, on the owner's
      `JustChat` as it is (Haiku, its system prompt, its skills and a
      copy of its memory): one ordinary message, then the end word, and
      what counts is the robot's OWN goodbye.

      | The request | Said it | Left it out | Said the opposite |
      |---|---|---|---|
      | as it was until that day | 3 of 10 | 7 | 0 |
      | with "say plainly that you are powering off (or shutting down)", deployed from 11:48 to the next deploy | 6 of 9 | 2 | 1 |
      | with "your reply must contain the words" | 13 of 16 | 3 | 0 |
      | that, and "the program powers the Pi off ..., by itself" | 9 of 10 | 1 | 0 |
      | that, and "even if you remember resolving not to": the one kept | 20 of 20 | 0 | 0 |

      The opposite, once: "This chat is ending, but I'm not switching
      the Pi off, so I'm not powering myself down." One of the three in
      the third row had the words asked for, about the chat: "I'm
      shutting down this chat, and I'll be here whenever you say hi."
      After "Shut down." the robot says "Shutting down now" readily, with
      any wording; it is after "Bye." that it left it out (with the old
      request, 7 times in 8).
    - The program's own part, for a goodbye that still does not say it
      (`agent.power_off_said`, used in `_say_farewell`):
      - It leaves the matter out: the program adds the owner's sentence,
        `POWER_OFF_SENTENCE`, "I am powering myself off now." (the first
        of `FAREWELL_POWER_OFF`, which is built from it), shown as a
        `robot>` line of its own and spoken with the goodbye in one
        piece.
      - It says that the Pi is NOT going off: the owner's fixed goodbye,
        `FAREWELL_POWER_OFF`, is shown and spoken in place of the robot's
        words, which stay on the screen and in the saved chat.
      - What counts as saying it: "power" or "shut" with "off" or "down"
        at most two words behind, "switch" or "turn" with "off", or
        "shutdown"; not when a chat or a conversation is what goes down.
        A part of the goodbye (up to the next comma or full stop, or
        "but", "so", "and", "because") that names it together with
        "not", "never", "without", "cannot" or "n't" denies it. "Going
        off" and "signing off" do not count, so such a goodbye gets the
        sentence as well: said twice over rather than not at all.
    - Only before a power-off. A spoken "stop", "quit" or "exit", and a
      "bye" in an interface started with `--no-power-off`, are as they
      were, and a goodbye there may say that the Pi stays on.
    - Tests: `TheGoodbye` has eight more (the sentence added after "bye"
      and after "shut down"; a goodbye that says it in its own words left
      as it is, the robot's of 2026-12-26 among them; one that denies it
      replaced; one that shuts the chat down given the sentence; a denial
      left alone where the Pi stays on; nothing added there; shown where
      there is no voice; what counts), and the request's new words are
      held in the test of the request. Thirteen faults put in on purpose,
      in two rounds, were each noticed. 2,554 tests on the desktop (192
      skipped).
    - How the checks were made, for the next one: a script fed over
      stdin, with a data folder of its own that holds copies of the
      owner's `agent_instructions.json`, `skills`, `agent_prompts` and
      the two files of `memory/JustChat`; the run set up as the program
      sets one up (`settings_from_entry`, `load_skills`); a console that
      hands the two messages over as heard, so no ear and no microphone;
      `speaking.say` a stand-in; `Agent._fall_asleep` and
      `_remember_unfinished` doing nothing, so the run is told the memory
      and writes none; every tool blocked but `user_prompt`,
      `conversation_cost` and `get_skill`; both lights' pins `none`; and
      `true` for the power-off, set before anything is imported. A
      conversation took about five seconds and a fifth of a cent. 65 of
      them that day, 6.7 cents. The last fourteen ran the final code
      from a scratch copy, before the push: ten with the request as it
      is (all ten said it), four with the old one (two left it out, and
      were spoken with the sentence added).
    - The memory's sentence was corrected the same afternoon, at 16:51,
      at the owner's word: "Correct the memory". In the paragraph "Ending
      and power" of the `JustChat` memory the resolve quoted above, one
      sentence, was replaced by four: 'A spoken "bye" or "shut down"
      really does power the Pi off: the program does it by itself right
      after my goodbye, and tells me so when it asks me for that goodbye.
      I never see it happen, because I am asleep by then; that is why I
      once took it for untrue and resolved to stop saying "I'm powering
      myself off", which was a mistake. On 28 December 2026 Roman asked
      that my goodbye then says plainly that I am powering off (or
      shutting down), not only that the chat is over, so I say it. When
      the program says only that the conversation ends, as after a spoken
      "stop", "quit" or "exit", the Pi stays on and I do not say that I
      am powering off.' The wording is the session's, shown to the owner
      in the reply of that day. Nothing else in the text changed (one
      line of its 127 differs, 4,888 words became 5,001). The diary is a
      record and was left as it is: its older entries still call the
      sentence a mistake, and none of them is among the newest 7 that a
      run and the keeper are shown.
      - How it was written: by a script fed over stdin that used the
        program's own `Store.set_memory`, so the text as it was is among
        the memory's earlier states (`memory_20261228_165121.md`; Roll
        back in the Memories window undoes the correction). The script
        stops unless `runs` is empty, no `robot.main` or `robot.tui` is
        running, and the old sentence is in the text exactly once. The
        watch was on, so a conversation could start at any moment: one
        of the owner's was in progress while the wording was being
        tried, and was over before the write.
      - The wording was tried BEFORE that, on a copy of the memory with
        the sentence replaced, without sound, as the requests had been
        (the script of the point above):

        | What was said to the robot | What its goodbye did |
        |---|---|
        | "Bye." or "Shut down.", the request as it was until that day | said it, 10 of 10 (3 of 10 with the memory as it was) |
        | the same, the request as it is | said it, 6 of 6 |
        | "Stop.", "Quit." or "Exit.", which leave the Pi on | claimed no power-off, 6 of 6 ("I'm ending this conversation now") |

        Asked "If I say bye out loud to you right now, what happens to
        you and to the Pi?" and "And if I say stop instead?", it
        answered rightly both times of two: "bye" powers the Pi off and
        it says so, "stop" ends the chat and the Pi stays on.
      - And what the keeper makes of such a goodbye, which is where the
        resolve had come from. One conversation ended by a heard "Bye."
        ("I'm powering off now, and I'll see you next time you say hi"),
        with its `you> (heard)` lines in the chat's file as the real
        console writes them, was remembered four times with `keep` false
        (Sonnet 5.6, 3 cents a call, nothing written). From the memory
        as corrected, twice: no change to the memory, and a diary entry
        with 'The voice then said "Bye", so I said goodbye and that I
        was powering off'. From the memory as it was, twice: a diary
        entry with "I wrongly said I was powering off, which I am meant
        to avoid" (the second time "a phrase I'm meant to stop using"),
        and once a change that put "I slipped again on 28 December 2026"
        behind the resolve. So with the firmer request and the old
        memory, every spoken "bye" from that day on would have been
        written down as a slip.
      - What it cost: 26 conversations on Haiku, 2.5 cents (in the
        check's own cost log, gone with its folder), and the four
        remembering calls, 12.6 cents (in no log).
      - What this rested on: the keeper learned that the Pi is powered
        off from this paragraph of the memory and from nowhere else (see
        "Why" above), and a shortening may reword the paragraph: only
        "Asked to remember" is kept word for word. The owner was told,
        and had the chat's file say it too: the next point. The request
        and the program's own part hold whatever the memory says.
      - The first real spoken "bye" with the final code and the
        corrected memory was the owner's, at 17:35 that day: "Goodbye
        for now, eh. I'm powering off now, so catch you next time you say
        hi.", and by what followed the Pi went off. The program's last
        line is in no file, so that had to be read from the next chat:
        it is named 39 seconds after this one was saved, which is a
        shutdown, the 28.6 s after which the watch's first look of a
        start comes, and the interface's own start (see "Getting back on
        the Wi-Fi", the Pi's clock: it goes on from where it stopped).
        And the watch starts no second chat for somebody who has stayed
        in view. The four conversations before it, from the deploy of
        12:24 on, had each been closed with "This conversation will be
        remembered at the next start".
    - The chat's record says it as well, since the evening of
      2026-12-28, at the owner's word: "add the power-off line to the
      chat's record". Before a power-off the program writes "  The
      program is about to power the Pi off: you said bye." (or "shut
      down"; `agent.POWER_OFF_NOTE`) on the screen and into the chat's
      `.txt`, after "Conversation ended." and before "Remembering this
      conversation...".
      - Why a line of its own. The program's line "Powering the Pi off
        now: you said bye." (`power.power_off`) comes when the run is
        wound down, after the remembering, and the chat's file was closed
        by then: it never was in a record. So nothing the keeper reads
        showed the power going, and the saved chat of a conversation did
        not tell whether the Pi had been powered off either. (That last
        line is in the record too since later that evening, see below;
        the keeper reads before it is written, so this one stays.)
      - How. `Agent._note_power_off` is the first step of `_end_run`,
        ahead of the remembering, which reads the file. It writes the
        line where `Agent._powers_off()` says so, and the power-off
        itself asks the same question after the winding down: a spoken
        "bye" or "shut down" where a power-off is allowed, and a run
        that ended well. A note, not an activity line, so it is there
        with Activity off; and indented by two spaces, which is how the
        keeper's prompt tells that model to know "the program's own
        notes". The wording is the session's and was shown to the owner
        in the reply of that day; no word of a prompt changed.
      - Not written: after a spoken "stop", "quit" or "exit", a typed end
        word, an empty reply, and a "bye" in an interface started with
        `--no-power-off`. And not for a run that was stopped or failed.
        Seen while reading, and left at first: when the robot's last
        reply before the word was cut off at the output limit, the run
        ended as an error and the Pi was NOT powered off, though the
        goodbye had said so by then. The owner had that put right the
        same evening: the point after this one.
      - On the screen only, at first: the program's last line, and the
        warning when the power-off command fails ("The Pi could not be
        powered off: ..."), so that a record with the new line and a Pi
        that stayed on had to be read as a command that failed. The
        owner had both put into the record the same evening: the last
        point of this day.
      - Tests: `TheRecordOfAPowerOff` in `tests/test_power.py`, seven at
        first (the line once, indented, on the screen and in the file,
        after the goodbye and before the cost; the words that were said;
        the program's last line in no file; the keeper's request holds
        it; there with Activity off; none where the Pi stays on; none for
        a run that ends as an error: that last one was turned round with
        the next point), and three lines more in `InTheInterface`. Nine
        faults put in on purpose were each noticed. 2,561 tests on the
        desktop (192 skipped) and 2,597 in a scratch copy on the Pi (4
        skipped, 90 s).
      - Tried on the Pi from that scratch copy, without sound, as above,
        but with the memory ON in the check's own data folder, so that
        the program wound the run down itself: after a heard "Bye." the
        screen and the chat's file read "robot> Cheers for the chat, eh.
        I'm powering off now, goodbye till we meet again!", "Conversation
        ended.", the new line, "Remembering this conversation...",
        "Remembered, by claude-sonnet-5-6, nothing new for the memory",
        the cost; the screen then had "Powering the Pi off now: you said
        bye." (`true` stood in for the command) and the file did not.
      - And what the line does by itself: that chat's record remembered
        again with `keep` false from the memory AS IT WAS, the resolve
        still in it. With the line, twice of two, the keeper called
        nothing a slip and put the memory right unasked: 'A spoken "bye"
        can make the program power the Pi off (it announced this after a
        heard "Bye" ...)', and "so a spoken "bye" does power me off".
        With the line taken out of the same record, once: "I said
        goodbye but also said I was powering off, a phrase I am meant to
        stop using". So the keeper no longer depends on the corrected
        paragraph alone. (One of the two changes also wrote down where
        the check's cost log was: the record of a finished chat holds
        the lines that came after the remembering, which the keeper of a
        real conversation never sees.)
      - What it cost: two conversations on Haiku with their remembering
        (the first try of the check stopped on a fault of its own after
        the run), about 6 cents, and three trial calls, 10 cents;
        nothing of it is in the owner's cost log.
    - A reply that was cut off before the word no longer keeps the Pi
      on, since later that evening, at the owner's word: "fix the rare
      gap so bye still powers the Pi off".
      - What the gap was. A reply cut off at the output limit
        (`max_tokens`, or the model's context window) is noted
        (`_truncated_note`), and the next reply in the loop takes the
        note away. The goodbye is not a reply of the loop. So when the
        word came straight after such a reply, the note was still there
        as the run was wound down, `_end_run` made the run an error, and
        the power-off wanted a run that had "completed": the robot said
        that it was powering off, and the Pi stayed on. Nothing else
        makes a run end otherwise once the word has been said: the
        goodbye's own failures and STOP are all caught.
      - What it is now. `_end_run` notes whether the run came to its end
        (`_ran_to_its_end`: its status was "completed") BEFORE the
        cut-off reply turns it into an error, and `_powers_off()` asks
        that, for the line in the record and for the power-off alike.
        The run is still an error for whoever reads its result (the
        status, the result file): only the power-off no longer hangs on
        it. A run that was stopped or failed is not powered off, as
        before, and before the winding down the answer is no.
      - Tests, in `tests/test_power.py`: three more in
        `AfterASpokenGoodbye` (cut off and then "Bye." or "Shut down.":
        the goodbye, the winding down, the power-off, in that order, and
        the status still "error"; the same where the call for the
        goodbye fails too; cut off and then a spoken "Stop." or a typed
        "bye": the Pi stays on), and in `TheRecordOfAPowerOff` the test
        of a run that ends as an error turned round (the line is
        written, once, and the power-off run) with one beside it that
        puts the question to a run made to end stopped or failed. Seven
        faults put in on purpose were each noticed. 2,565 tests on the
        desktop (192 skipped) and 2,601 in a scratch copy on the Pi (4
        skipped).
      - Tried on the Pi from that copy, without sound, with a reply that
        was really cut off: the check set the output limit to 300 tokens
        for one reply (`learned.output_caps`, which the request reads)
        and asked for a story of a thousand words. Then a heard "Bye.":
        the robot's own goodbye ("... so I'm powering off now. Goodbye
        till we meet again, eh!"), "Conversation ended.", the line, the
        cost, "Powering the Pi off now: you said bye.", and the command
        was run (`true` stood in for it); the run's status was "error".
        Then the same with "Shut down." and a limit of 1 token for the
        goodbye, so that none was to be had: the fixed goodbye, the line
        with "you said shut down", the command run. And with "Stop.":
        no line, nothing run. Three conversations on Haiku, half a cent.
    - The record holds what the power-off itself says, since the end of
      that evening, at the owner's word: "add the power-off failure
      warning to the chat's record". A chat that ended with a power-off
      now ends "Powering the Pi off now: you said bye.", and where the
      command failed, "warning: The Pi could not be powered off: sudo: a
      password is required" (the reason as the command gave it) stands
      under that.
      - How. The chat's `.txt` was closed at the end of `_end_run`, and
        the power-off came after. It is closed last now
        (`Agent._close_record`, in a `finally` of `run`, so also when
        the winding down or the power-off breaks), and nothing else
        moved: the cost is logged and the chat saved before the
        power-off, as ever. No line is lost to the power going: the
        transcript hands every line to the system as it is written, and
        `power.power_off` has the system write everything to the card
        (`os.sync`) after its line and before it runs the command.
      - How a record reads now. "The program is about to power the Pi
        off" with "Powering the Pi off now" under the cost line and
        nothing after it: the command was taken. A warning after it: it
        failed, and why. The first line without the second: the program
        was stopped or killed while it remembered or logged.
      - The keeper of that conversation sees neither: it reads before
        the winding down is over, which is why the line of the point
        above stays. A remembering that is made up for at the next start
        reads the whole file, the warning with it.
      - Tests, in `TheRecordOfAPowerOff`: the test that held the last
        line out of the record turned round (it is there once, under the
        cost line), and four more (the warning of a power-off that
        failed ends the record; on the Pi alone, the same with a command
        that really fails, run through bash; the record is closed and
        the console has let go of it when the run is over, after a
        power-off, a typed end and nobody there; it is closed even when
        the power-off breaks). Five faults put in on purpose were each
        noticed. 2,569 tests on the desktop (193 skipped) and 2,605 in a
        scratch copy on the Pi (4 skipped).
      - Tried on the Pi from that copy, without sound, two conversations
        ended by a heard "Bye." (a third of a cent). With a command in
        place of the power-off that fails as sudo would (`echo 'sudo: a
        password is required' >&2; exit 1` in `ROBOT_POWEROFF_COMMAND`),
        the chat's file ended: the goodbye, "Conversation ended.", "The
        program is about to power the Pi off: you said bye.", the cost,
        "Powering the Pi off now: you said bye.", "warning: The Pi could
        not be powered off: sudo: a password is required". With `true`
        it ended at "Powering the Pi off now: you said bye.". Both times
        the file was closed, and a line said on the console after the
        run was in no file.
  - Since 2026-12-29 the head goes to its home before that goodbye, and
    stays there until the power is gone, at the owner's word ("make the
    head return to the base position ... when I say the "bye" or "power
    off"? commands are given (and also not keep following me), and of
    course before the Pi loses power"). All of it is in "The head", "The
    code", the point "At rest before a power-off"
    (`docs/claude/head.md`). What it is here:
    - `_next_convo_message` calls `Agent._rest_head` as soon as a heard
      word has set `power_off`, before `_say_farewell`; `run` calls it
      once more between the winding down and `power.power_off`.
    - A run that powers the Pi off now reads, on the screen and in the
      chat's file: `you> (heard) Bye.`, "The head is at its home (pan 0,
      tilt 20 up) and stays there: the Pi is about to be powered off."
      (an activity line, once), the goodbye, "Conversation ended.", "The
      program is about to power the Pi off: you said bye.", the
      remembering, the cost, "Powering the Pi off now: you said bye.".
    - The busy light is on during the first move, as for all the run
      does once the word is heard. The second comes after the light has
      been put out, right before the power: 0.3 s in which nothing
      moves, unless a look had turned the head again meanwhile.
    - "Power off" was not a word that ends a conversation then: the two
      that powered the Pi off were "bye" and "shut down". The owner had
      it made the third the same morning: the next point.
  - Since 2026-12-29 "power off" does the same as "bye" and "shut down",
    at the owner's word ("add "power off" as a third power-off phrase"),
    after they had named it with a question mark in the request for the
    head and been told that it was no word of the program's.
    - `agent.POWER_OFF_WORDS` is ("bye", "shut down", "power off"), and
      "power off" is a sixth end word (`console.CONVO_END_WORDS`): typed,
      it ends a conversation and nothing more, as the other two do.
      `convo_end_word` takes "poweroff" and "power-off" for it
      (`_END_WORD_SPELLINGS`); "power off the lights" and "Power off,
      please." stay ordinary messages, as does "power of".
    - Everything that hangs on the two hangs on the three, with no line
      changed for it: the request for the goodbye names the words ('has
      just said "power off" out loud'), the sentence the program adds or
      puts in its place, the head taken home, the line in the record
      ("The program is about to power the Pi off: you said power off.")
      and the program's last line. No word of a prompt changed: the
      request takes the word as it takes the other two.
    - What the speech service writes, tried on the Pi first, into memory
      alone (no sound played, no microphone; $0.0015 at xAI): xAI's voice
      said "Power off.", "Power off!", "power off", "Poweroff." and
      "Power-off.", and xAI's speech-to-text wrote each of them "Power
      off", with no full stop. "Power off, please." and "Power off the
      lights." came back as they were said. The owner's own voice was
      not tried.
    - The interface's Help names the three (its paragraph on Hands-free
      was reworded to keep its four lines: a test pages through that
      text and looks for a heading where it used to be), and so do
      `--no-power-off`'s help and the README.
    - The robot's own `JustChat` memory, read that morning by a search
      for the words (one line, its paragraph "Ending and power"): 'A
      spoken "bye" or "shut down" makes the program power the Pi off
      right after my goodbye ...', and at its end 'If someone says
      "power off", get a clear "yes" before sudo poweroff. I don't run
      shutdown commands unasked.' So until this day a spoken "power
      off" was a message to the robot, which by that sentence asks and
      then powers the Pi off itself, with its shell: outside the
      program's way, with no winding down of the run and no goodbye of
      the program's. A bare "power off" no longer reaches the model. A
      sentence with the words in it ("Power off, please.")
      still does, and the memory still tells the robot to ask and then
      run the command itself. The memory is the owner's and was NOT
      changed: the request for the goodbye and the line in the record
      tell the robot what happens each time, whatever it remembers (the
      three goodbyes of the trial below were made with a copy of this
      memory). The owner was told of the sentence.
    - Tests: eight more. Three in `EndWords` (`tests/test_console.py`:
      however it is written; not inside a sentence, with what the
      speech service wrote; the six end words), three in
      `AfterASpokenGoodbye` (`tests/test_power.py`: it powers the Pi
      off as the two do; inside a sentence it is answered as a message;
      the last line names it), two in `TheGoodbye`
      (`tests/test_handsfree.py`: the request names it; in a
      conversation that may not power the Pi off, "shut down" and
      "power off" only end it, as "bye" does). And the phrase stands
      beside the other two in six tests more (a typed one, a reply cut
      off before it, the sentence added to a goodbye that leaves the
      power-off out, the note in the record, the head taken home, and
      the head left alone where the Pi stays on).
    - Ten faults put in on purpose, one at a time. Nine were noticed at
      once. The tenth was not: "power off" powering the Pi off in a
      conversation that may not (`--no-power-off`). The tests of that
      said "bye" and nothing else; one was added and one made to say
      all three, and the fault is noticed. 2,609 tests on the desktop
      (193 skipped).
      On the Pi 4 the 738 tests of the files this touches pass in a
      scratch copy (1 skipped); the whole suite was not run there, a
      conversation of the owner's being in progress.
    - Tried on the Pi from that copy, without sound, as the checks of
      2026-12-28 were (the point "How the checks were made" above): a
      data folder of its own with copies of the owner's instructions,
      skills, system prompts and the `JustChat` memory, the messages
      handed over as heard, the memory's two steps doing nothing, a
      command that writes the time down for the power-off, and no
      calibration of the head, so nothing moved. Three conversations on
      `JustChat` as it is (Haiku), each one ordinary message and then
      "Power off" (once "Power off."): three of three goodbyes said it
      in the robot's own words ("... I'm powering off, and I'll see you
      next time.", "Right then, I'm powering off now, so goodbye till
      we meet again ...", "I'm powering off now ..."), the record had
      "The program is about to power the Pi off: you said power off."
      and "Powering the Pi off now: you said power off.", and the
      stand-in was run once each time. $0.0060 in all, in the check's
      own cost log, which went with its folder.
    - Not tried: the phrase through the real microphone, in the
      owner's voice or anybody's.
    - Deployed at 10:43 (`79422ec`); the 564 tests of the end words,
      the power-off, hands-free, the head and the watch pass in the
      checkout. A conversation the watch had started at 10:20 was in
      progress: it keeps the code it started with, in which the phrase
      is still a message to the robot, until it ends.
  - Tried on the Pi with a stand-in for the command (`date +%T.%N >
    /tmp/zz-poweroff-asked`, exported before the check's tmux server
    started; `tmux show-environment -g` confirmed it): a paid hands-free
    chat on Haiku ($0.0022), the speakers' "Bye.", then the goodbye,
    "Conversation ended.", the cost-log line, and the line that says
    the Pi is powering off. The saved chat was written at
    10:31:48.76 and the stand-in was run at 10:31:48.83. The check first
    made sure that no run was in progress and nothing else was listening:
    another run hearing its "Bye." would have switched the Pi off. The
    real `sudo poweroff` was not run by a session; passwordless sudo is
    what it needs, and the Pi has that.
  - After the narrowing, the same check with the speakers saying "Stop."
    ($0.0004): `you> (heard) Stop`, the goodbye, "Conversation ended.",
    the cost-log line, and no line about powering off; the stand-in was
    never run.
  - The real thing was tried by the owner that morning, after a restart
    of the Pi that came up through the autostart on this code: "All the
    above changes work well, the Pi is now powered off."
  - Hands-free hears whoever speaks: a "Bye." from a radio switches the
    Pi off. With autostart on, the Pi's life is then: power on, run,
    listen, "bye", off.
  - Tried with a paid hands-free chat on Haiku ($0.0004), in a tmux of
    its own: after the speakers' "Bye." the chat showed `you> (heard) Bye`
    and the `robot>` goodbye, and a `hearing.listen` started the moment
    the chat's recorder was gone heard "This conversation now. Good to
    have known you." (its own first second is thrown away). No file was
    left in `tmp`.
  - That check's first try failed by its own timing: "the last line is
    `you>`" is still true while the message just spoken is being worked
    out, so the next line was played too soon. A check waits for the Nth
    `(listening: speak, or type)` line, the prompt and a running
    `arecord`. The failed try did show the fallback: with the microphone
    taken by the check, the chat said "Hands-free has stopped listening:
    ... Device or resource busy. Type instead." and went on at `you>`.
- `tests/test_handsfree.py` (59 tests on 2026-12-07, 87 on 2026-12-10; 7
  need `select` and are skipped on Windows): the segmenter on made-up
  sound, the ear on a stand-in recorder that writes through a real pipe
  (`TheEar`, with the tries of "A recorder that ends by itself"), the
  note of an ear that was opened again (`AnEarThatWasOpenedAgain`), both
  consoles with a stand-in ear, the goodbye, and the replies the program
  says (`TheProgramSaysTheReplies`).

## A recorder that ends by itself

Since 2026-12-10, at the owner's word ("build the microphone reopen fix"),
after the watch went to a photo every ten seconds (see "Every ten seconds"
in `docs/claude/watch.md`): the microphone is the webcam's, and a recorder
is now more often started, or running, while the camera takes a photo.

Since 2026-12-25 the ear gives its microphone up for one thing more: a
turn of the head by the watch (see "The head follows" in
`docs/claude/watch.md`). The webcam sits on the head, its microphone
beside the servos, and the watch asks through `robot.turns` as it does for
a photo on a Pi 3. The ear's part is the same code and the same state,
`camera`: closed while the file is there, not in the middle of what
somebody is saying, the listening light out, and opened again after it.
With somebody in view who keeps moving that can be three times in twenty
seconds, each a second or two.

- Until then a recorder that ended by itself ended listening for the rest
  of the wait (`Ear.problem`: "Hands-free has stopped listening: ... Type
  instead."), and neither console opened the microphone again before the
  next wait. In a headless conversation of the watch's nobody types, so it
  heard nothing more until the watch ended it.
- Now the ear starts the recorder again itself, on its own thread
  (`Ear._reopen`), so both consoles' loops are as they were: after
  `REOPEN_AFTER` (3 s), and again while starting fails (no microphone found
  for a moment: a USB device coming back after a reset), up to
  `REOPEN_TRIES` (5) tries in a row. A recorder that starts and ends at
  once costs a try. One that gives a tenth of a second of sound starts the
  count anew and leaves `Ear.note`, "the microphone stopped (arecord's
  complaint) and was opened again", which the console shows once, as
  "Hands-free: ...". Only when every try has failed is listening at an
  end, as before: "the microphone stopped: ... (tried 5 times to start it
  again)". The busy microphone of the check above would now be tried for
  some 15 s before that.
- While it waits to start again, `state` is `REOPENING`, and the
  interface's bottom line says "The microphone is not working: trying
  again..." (until later that day "The microphone stopped: opening it
  again..."). Each new recorder gets a new `Segmenter`, so its first
  second, the thump of a microphone that was resting, is not looked at.
- A `stop()` during the pause is at once (the thread waits on the stop's
  own event). The recorder is swapped under a lock, and one started while
  `stop()` ran is ended by the thread itself: none is left recording for
  nobody.
- A microphone that cannot be opened when a wait begins, later that day,
  at the owner's word ("cover the missing microphone at the start too"):
  it is tried again the same way. `start()` is False only where hearing
  cannot work at all (no recorder program, or no key), which no pause
  mends: that is tried once in a wait, as before ("one try for each wait,
  not ten a second", in the tests, whose stand-in ear now gives that
  reason). Any other failure to open (no microphone found, the recorder
  program failing to start) is kept as the reason, and the thread starts
  with the tries. The note then says "the microphone could not be opened
  at first (...) and was opened a moment later", and after the last try
  the problem is "the microphone could not be opened: ... (tried 5 more
  times)". Not tried live: when the session came to it, a conversation of
  the owner's had the microphone, and the check stopped itself. What is
  new there is only the first lookup failing; the tries themselves are
  the ones tried below.
- Tried on the Pi that day, from a scratch copy, on the real microphone,
  with a stand-in for the transcription (nothing sent, nothing kept) and
  no run in progress. An ear's `arecord` killed with SIGKILL was followed
  3.3 s later by a new one, with the note above and no problem, and after
  `stop()` none was left. Then, five times, an ear started the moment the
  watch's `v4l2-ctl` appeared, the photo still going after the start: all
  five recorded, and the kernel said nothing about the USB. With the three
  of 2026-12-08 (see "What it waits for" in `docs/claude/watch.md`) and one
  more that afternoon, nine recorders in nine started during a photo on
  the Pi 4. The failure of 2026-11-22 was on the 3 A+.
- Tests: eight in `TheEar` (started again and listening goes on; every
  try failed; the count starts anew; the microphone gone for a moment; a
  stop during the pause; a recorder started as the ear is stopped; a
  microphone missing when listening begins, found on the next try; a stop
  during those tries) and one changed (a microphone never found is a
  problem after the tries), the note shown once by the console, and the
  interface's bottom line.

## The program says the replies

Since 2026-12-09, at the owner's word. The owner had asked why a
conversation of 52 spoken messages made 112 calls (see "What was
measured" in `docs/claude/watch.md`), was told that a reply said with
`speak` and then repeated as text is two calls, and said: "Make that
change BUT i want it only to occur as a feature of Hands-Free Instruction
runs".

- What it is: in a conversation (Convo on) that STARTS with Hands-free
  on, on a Pi that can speak (`speaking.available`), the program says
  each reply itself once the model has ended its turn
  (`Agent._say_reply`, `speaking.say`, as the goodbye already was), and
  then asks for the next message. The model writes the reply and calls
  no tool for it: one call.
- The run is told so. `Agent._freeze_run` sets `speaks_replies` and adds
  `prompts.HANDS_FREE_RUN` to the block that differs from run to run,
  after "About this run" (not to the cached prompt: a hands-free run
  and one that is not still share that). The sentence was shown to the
  owner and approved as written, and is the owner's like the rest of
  the prompt: "This is a hands-free run: the person speaks to you
  through the microphone, and the program itself says each of your
  replies aloud, exactly as you write it. Do not use the speak tool for
  a reply, whatever the instruction or a skill says about speaking your
  replies: just reply, in words that are good to hear."
- Decided at the start, like everything a run is told. The box ticked
  in the middle of a run makes it listen and nothing more; the box
  cleared stops the speaking (`_say_reply` looks at `console.hands_free`
  each time), though the run was told otherwise.
- Never twice: when the model has used `speak` since the person's last
  message (`_spoke_aloud`: `speak` unless `play` is false), the program
  does not say that turn's reply. So an instruction or a skill that
  still asks for `speak` is heard once and costs two calls, as before.
- STOP or Ctrl-C during the speech ends the speech, not the
  conversation. Speech that fails is a warning (`The reply could not be
  spoken: ...`) and the conversation goes on.
- Not spoken: a single task's replies, the questions of `user_prompt`,
  and anything in a run that did not start hands-free. A headless chat,
  a piped run and a child run never are hands-free.
- What still told the robot on the Pi to speak with its tool, that day:
  the texts of four instructions (`JustChat`, `SelfChatPI`,
  `HandsFreeChatAgent`, `HeadlessAgentTest`) and the skill
  `robot-identity` ("ALWAYS speak your replies before typing them to
  me"). Asked which to change, the owner chose `JustChat` only: its
  sentence "Say EVERY reply aloud before you end your turn, then give
  the same words as your text reply." was taken out by a session at
  07:54 (through `robot.instructions`; the library as it was is
  `~/robot-data/tmp/agent_instructions_before_2026-12-09.json`). The
  others are as they were; the sentence the run is told is there to
  outweigh them.
- Tried on the Pi before it was pushed, in a scratch copy with a tmux
  (`zz-ui`) and a data folder of its own holding copies of the owner's
  skills, the prompt `JustChat` and the instruction with the sentence
  taken out, on Sonnet as the real one, the power-off replaced:
  - The opening reply and the reply to a question said through the
    speakers ("What is two plus two?") were one call each, with no
    `[tool: speak]` line, although `robot-identity` was enabled and
    says to speak.
  - A second run with a watch on the players: one `aplay`, playing
    `tmp/say_<pid>.wav`, the program's own.
  - A radio or television was on in the room: the question was heard
    together with a news item, and the robot said so. With that sound
    going the interface stayed at "Hearing you..." and a "Stop." said
    through the speakers did not end it; the trial was ended by signal.
    That is the segmenter with continuous speech in the room, not this
    change.
- Seen for real at 08:07 that morning, in a `JustChat` conversation of
  the owner's (`JustChat_2026-12-09_080713`): four spoken messages, six
  calls (the opening, three replies of which one took a second call for
  `get_current_datetime`, the goodbye), no `speak` call, and the owner
  heard the replies. 6.7 cents: 4.8 the first call, 0.7 the
  remembering, about a quarter of a cent for each later reply. The
  owner had deleted the `JustChat` memory before it (their own doing,
  confirmed), so nothing remembered asked for speech; a memory that
  says replies are to be "spoken aloud" may still have a model use
  `speak` now and then: heard once either way.
- There is no switch of its own for this, as the owner was told: it
  goes by Hands-free at the start of the run, Convo, a Pi that can
  speak, and the model not having spoken in the turn. A conversation
  that listens but is not spoken for would be a new option; not asked
  for.
- For a check that must stop when `~/robot-data/runs` is not empty:
  with the watch on and the API's looks, the folder holds the look's own
  file for the first ten seconds or so of every minute. The first try of
  this trial stopped on that. Wait out those seconds, then look. A look
  of YOLOE's (the Pi's since 2026-12-10) is no run and leaves no file
  there; the watch's conversation does, for as long as it runs, and that
  one IS a run of the owner's. That
  morning the folder also held a stale `agent_run_4759.json.*.tmp`
  from 06:40 with no process behind it (left alone, the owner told):
  a check goes by the `agent_run_N.json` files and the processes. It was
  removed on 2026-12-10, and since then the start-up clean-up removes
  such files (see "Cost, chats, records" in `docs/claude/agent.md`).
- `tests/test_handsfree.py`, `TheProgramSaysTheReplies` (13 tests), and
  two tests of the interface that now expect the reply to be said.

## The listening light

Asked for by the owner on 2026-12-04 and planned by a session that day.
The code was written on 2026-12-15, when the owner said they would wire
the LED next ("a green LED that will be on ONLY if the robot is listening.
Make sure it does not go on too early (and miss my replies!)"). The points
under "Built" are what was done and measured; the plan after them is kept
as it was written on 2026-12-04, and where the two differ, "Built" holds.

### Built

- The code is the plan's: `robot/light.py` (new) runs `pinctrl set 24 op
  dh` or `dl`; `ROBOT_LISTEN_LIGHT_PIN` names another GPIO number, or
  `none`. Where there is no `pinctrl`, or no pin, nothing happens. A
  failure is returned once and the light is then left alone for the rest
  of the program; the ear puts it in its `note` ("the listening light
  cannot be switched (...); listening goes on without it"), which the
  chat and the interface show as a warning.
- `robot/handsfree.py`: a state `opening` (the ear starts in it, and a
  recorder started again goes back to it), and `Segmenter.ready` (the
  floor is set). The ear is `listening` only once the segmenter is ready.
  The light is on in `listening` and `hearing`, off in every other state
  (`handsfree.LIT`), switched only when that changes.
- Only an ear whose recorder has given sound touches the light: at the
  first chunk it puts it out (`_lit` goes from None to False), so an ear
  that never gets the microphone (another interface has it) never
  touches it. `stop()` puts it out before the recorder is killed, and
  under the light's lock nothing lights it once stopping has begun. The
  thread's `finally` puts it out whatever ended it.
- `robot/tui/app.py`: " Opening the microphone... " on the bottom line in
  `opening`, the plan's suggested wording (the owner may change it). The
  chat's `(listening: speak, or type)` line is as it was, as planned.
- Not done, as the plan left them for later: `microphone_listen` does not
  light it, and there is no flicker while `hearing`.
- `pinctrl set` needs no root: the user is in `gpio`. Tried on the Pi
  that evening with nothing wired: `op dl`, `op dh`, then `ip pd`, the
  pin's state before (`24: ip pd | lo`), put back.
- Tests: `tests/__init__.py` sets `ROBOT_LISTEN_LIGHT_PIN=none`.
  `tests/test_light.py` (9) has the command, the pin from the environment,
  nothing without `pinctrl`, a failure said once. `TheListeningLight` in
  `tests/test_handsfree.py` (6) counts the chunks fed at each switch: out
  at 0, on after chunk 11 (`LEAD_IN_CHUNKS + 1`), out when the utterance
  is handed over and on again after the words (until 2026-12-21: below),
  out at `stop()` and when a
  recorder ends, on again 11 chunks into the new one, never touched by an
  ear that cannot start, and a failing light still hears. 2,120 tests
  pass on the desktop (168 skipped) and in a scratch copy on the Pi (11).
- On the Pi in the scratch copy, the real ear and the real GPIO24 with
  sound from a stand-in at real pace (a chunk a tenth of a second) and a
  stand-in transcriber of 0.8 s, `pinctrl get 24` read every 20 ms: low
  while `opening`, high from `listening` at 1.02 s and through `hearing`,
  low while `working` (4.93 s), high again at 5.73 s, low after `stop()`.
  A first run showed the pin low throughout: the script imported from
  `tests`, whose `__init__` had set the pin to `none` after the script
  had cleared it.
- Then the real microphone (no run in progress at 21:40, three waits of
  2.5 s, 4 s apart, a transcriber that sends nothing): the light came on
  at 1.23, 1.16 and 1.24 s, at the very moment the state became
  `listening`, and was low after each stop. (On 2026-12-07 the eleventh
  chunk came at 1.33 s.) Nothing was said into it. The pin was left `ip
  pd`, as found.
- Wiring as in the plan below: pin 4 (5V), pin 18 (GPIO24), pin 20 (GND).
  The amplifier is on pins 2, 6, 12, 35 and 40, and its driver holds
  GPIO4 (pin 7), none of which the light uses. So the notes had it. The
  owner's photo of 2026-12-24 shows it built with one wire of its own,
  on pin 18: its 5 V and its ground come from the breadboard's rails,
  which pins 4 and 6 feed for the amplifier as well, and no wire leaves
  the header at pin 20 (see "Target device", "The header's pins"). It
  works the same: every ground pin of the header is one ground. The
  lamp itself was not seen lit that day. No ear listened during the
  checks, so at 17:35, with no run in progress, the pin was switched on
  for two seconds (`pinctrl set 24 op dh`: it read high, and low again
  after) while the webcam took four frames before, four during and four
  after, compared on the Pi block by block and removed. Nothing in the
  picture changed with the lamp, beyond what changes between two takes
  by itself: the lamp is not in the camera's view. Whether it lights is
  the owner's to see.
- The LED was wired and tried by the owner on 2026-12-21, as planned: an
  ordinary green one (2.06 V measured across it), 2.2 kOhm to the
  transistor's base, and 220 Ohm for the LED at first (about 13 mA, "a
  little dull"), then the plan's 150 Ohm (about 19 mA).
- A blink after a spoken reply, seen by the owner that day ("the green
  LED goes off (as it should) but then it sometimes briefly blinks"),
  and put right. The ear went back to `listening` as soon as it had put
  the words where `take()` finds them, and whoever waits looks there
  every tenth of a second and then stops the ear: the light was on for
  whatever was left of that tenth, so sometimes long enough to see. Since
  then an ear that has handed words over does not light it again
  (`Ear._handed`). What is said in that moment is dropped with the ear
  anyway, so a light there invited speech nobody hears. A piece without
  words still puts it back on. The ear's `state` is as it was
  (`listening` after the words): only the light differs.
  `TheListeningLight` has a test for it (7 now), and the one that had
  the light "on again after the words" now gives no words. On the Pi
  (the 3 A+) after the deploy, no run in progress: all 2,184 tests pass
  (3 skipped), and with the real GPIO24, sound from a stand-in at real
  pace, a stand-in transcriber of 0.5 s and a waiter that takes the
  words and stops the ear only half a second later, `pinctrl get 24`
  read every 15 ms: high from 1.02 s (`listening`) through `hearing`,
  low from 3.94 s (`working`), and low in all 32 readings between the
  words (4.45 s, the state `listening` again) and the stop (4.95 s).

### The plan (2026-12-04)

What is suggested here was suggested by a session and is not the owner's
decision until the owner says so.

- What the owner asked for. A spoken reply sometimes loses its first
  words, because the robot "does not start to listen straight away". An
  LED is to light when the robot is in listening mode, so that the owner
  can speak "without the start of my message being missed, or ignored
  completely".
- Why words are lost, from reading the code. (The times were measured
  three days later: further down.)
  - The microphone is closed while the robot thinks, talks and uses
    tools (above: "The microphone is open only during the wait").
    `speak` returns when `aplay` has ended. Its result then goes back to
    the model, which is called once more to end its turn, and only then
    does the wait begin. That is seconds, and how many is not known.
  - `Ear.start` then lists the microphones and starts `arecord`, and the
    segmenter does not look at the first ten chunks (`LEAD_IN_CHUNKS`).
  - The eleventh chunk sets `floor`. Somebody who is already talking
    then is taken for the room: speech counts only above 2.5 times that
    level, so not until a pause has let the floor sink. A short message
    with no pause in it is never cut out at all: "ignored completely".
  - The half second kept from before the speech does not help: nothing
    of the first ten chunks is kept.
  - The screen says it too early. `Ear.state` is `listening` from
    `__init__` on, before the microphone is open. So the interface's
    bottom line says "Listening: speak, or type your message" a second
    or more before it is true, and the chat prints `(listening: speak,
    or type)` as the wait begins.
- Measured on the Pi on 2026-12-07, at the owner's request: from the
  moment a wait begins (an `Ear` is made, which is when the interface
  highlights the reply box) to the moment the ear really listens. A
  script fed over stdin made an `Ear` ten times in a quiet room (level
  75 to 85), with a transcriber that sends nothing, and noted when each
  chunk reached the segmenter. No run was in progress; no paid call.
  - Finding the microphone and starting `arecord`: 0.01 to 0.02 s.
  - The first chunk arrives after 0.33 to 0.34 s when the microphone had
    been closed for 3 s or more (as between the waits of a conversation),
    and after 0.16 s when it had been closed for 0.3 s only. The rest is
    the device opening.
  - The tenth chunk, the last one not looked at, arrives at 1.21 s (1.03
    s after the short gap), and the eleventh, which sets `floor`, at 1.33
    to 1.34 s (1.16 s). The times of the five long-gap tries differed by
    a hundredth of a second.
  - So what is said in the first 1.2 s after the highlight is lost, and
    whoever speaks between 1.2 and 1.35 s is taken for the room. Told to
    the owner as: wait a second and a half.
  - The thump at the start is in these figures too: after a 3 s gap the
    first chunks were at 210 to 340 (1,691 the very first time) and back
    under 100 by the eighth; after the short gap there was none.
  - Not measured: the seconds between the robot's last spoken word and
    the start of the wait (the call that ends its turn), during which the
    microphone is closed.
- So the light comes on when the eleventh chunk has been taken in, not
  when the wait begins. Only the ear's own thread knows that moment.
- What the light shows:

  | The robot | The ear's state | Light |
  |---|---|---|
  | thinks, talks, uses a tool, or hands-free is off | there is no ear | off |
  | opens the microphone and lets it settle, a good second | `opening` (new) | off |
  | listens | `listening` | ON |
  | hears somebody speak | `hearing` | ON |
  | has what was said turned into words | `working` | off |
  | waits to start a recorder again (since 2026-12-10) | `reopening` | off |

  After the last word it stays on for the pause that ends a message (15
  chunks) and then goes out: the message is taken. A piece without words
  puts it back on, as the listening goes on. The last row was added on
  2026-12-10, when the ear got that state (see "A recorder that ends by
  itself"): a new recorder gets a new `Segmenter`, so after a `reopening`
  the light stays dark through the lead-in again, as at the start.
- The owner's decisions, made the same day. The light is green ("A green
  led for listening!"; red or amber had been suggested). And it is built
  with a transistor, on 5 V, for a bright light ("i want the bright
  transistor circuit").
- How that circuit works: the pin does not feed the LED. It opens a
  transistor, and the transistor lets the LED's current run from a 5V
  pin to ground. So the LED can have up to 20 mA where the pin itself
  would give it a few, and a green LED of the bright kind gets the
  voltage it needs. The pin gives only the 1 mA that opens the
  transistor. High is still on: the code is the same as for an LED
  straight on the pin.
- There are two kinds of green LED, and which one the owner has is not
  known. The ordinary kind, mostly with a green lens and a yellowish
  green light, needs about 2.1 V. The bright kind ("pure" or "true"
  green, mostly with a clear lens and a bluish green light) needs 3.0
  to 3.4 V, which a pin's 3.3 V barely reaches. On this circuit both
  work, with the same resistor (below). The figures here and below are
  typical ones as remembered, nothing was measured.
- The parts:
  - One green LED. A diffused lens is seen from all sides; a clear one
    throws its light forward like a torch and is weak from the side. A
    10 mm LED works on the same circuit.
  - One small NPN transistor: BC547, BC337, 2N3904 or 2N2222.
  - One resistor of 150 Ohm for the LED and one of 2.2 kOhm for the
    transistor's base.
  - Three jumper leads with female ends for the Pi's pins, two leads
    long enough for the light to sit beside the webcam, and a small
    piece of stripboard for the transistor and the two resistors (a
    breadboard for the first try).
- The wiring:

  | From | To | What it is |
  |---|---|---|
  | Pi's pin 4 (5V) | the 150 Ohm resistor, then the LED's long leg | The LED's power |
  | the LED's short leg (the flat side of its rim) | the transistor's collector | The transistor opens and shuts the LED's way to ground |
  | Pi's pin 18 (GPIO24) | the 2.2 kOhm resistor, then the transistor's base | The pin opens the transistor when it is high |
  | the transistor's emitter | Pi's pin 20 (GND) | Ground |

  - With 150 Ohm the bright kind of green (about 3.2 V) gets about 11 mA
    and the ordinary kind (about 2.1 V) about 19 mA, so 150 Ohm suits
    either. 100 Ohm gives the bright kind about 17 mA and is too little
    for the ordinary kind (28 mA, where 20 is the usual limit). Should
    it glare: a larger resistor, 330 Ohm for about 5 mA.
  - The base: (3.3 V - 0.7 V) / 2.2 kOhm is about 1.2 mA from the pin,
    which opens such a transistor fully for 20 mA. 1 kOhm will do too.
  - The transistor's legs. The base is the middle leg in all four
    types. Which outer leg is the collector differs: with the flat side
    towards you and the legs down, a BC547 or BC337 has collector, base,
    emitter from left to right, and a 2N3904 emitter, base, collector;
    a 2N2222 in plastic goes by its maker. All as remembered: check the
    part's sheet. The wrong way round, collector and emitter are
    swapped: the light is weak or dark and nothing is harmed. Turn the
    transistor round.
  - While the pin is low the transistor is shut and the light dark, and
    so before the program has set the pin: it rests low (read on the
    Pi, below).
  - Pins 18 and 20 are the 9th and 10th of the row at the board's edge,
    counted from the SD card's end, and pins 2 and 4 the first two of
    that row (the USB port is at the other end). Pin 17, opposite
    pin 18, is 3.3 V.
  - Why these: GPIO24 and the ground beside it are clear of the
    amplifier's pins (6, 12, 35 and 40, see "Sound") and of the head's
    (1, 3, 5 and 9, see "The head"; 14 in place of 9 since 2026-12-24),
    and GPIO24 has no second job that
    anything here uses. The amplifier's plan had "pin 2 or 4" for its
    5 V: the light takes pin 4, and the amplifier was wired to pin 2
    when it was built (2026-12-15). Its driver also holds pin 7 (GPIO4,
    for SD), though nothing is wired there. Pin 22 (GPIO25)
    is on the other side of the same ground, for a second light.
  - The 5V lead goes to the LED's resistor and nowhere else. 5 V
    straight on a GPIO pin can destroy the pin or the Pi: the pins are
    for 3.3 V. Wired with the Pi off, and looked over before it is
    powered. The 5V pins are a tap on the supply (see "Target device"):
    20 mA taken there is nothing.
  - The robot's own photos are taken between waits, when the light is
    off: beside the lens it does not shine into them.
- Not chosen: the LED straight on the pin (pin 18, a resistor of 330
  Ohm, the LED, pin 20), with no transistor. An ordinary green LED gets
  about 3.6 mA that way ((3.3 V - 2.1 V) / 330 Ohm; a pin is good for
  16 mA and all of them together for 50 mA, as remembered) and the
  bright kind next to nothing: the fainter light.
- Read on the Pi on 2026-12-04, nothing set:
  - `pinctrl` is there, and `gpioset`, `gpioget` and `gpioinfo` (libgpiod
    2.2.1). The venv can import `lgpio`, `gpiozero`, `RPi.GPIO` and
    `gpiod`. The user is in the group `gpio`, which `/dev/gpiochip0` and
    `/dev/gpiomem` belong to.
  - `pinctrl get 16,17,22,23,24,25,26,27` worked without `sudo`: all
    eight are inputs and low. One such call took 4 ms. `pinctrl set` was
    NOT tried: should it want root, `sudo -n` is there.
  - `gpioinfo` names no user for any line of the header, and
    `config.txt` switches on nothing that takes header pins.
  - `/sys/module/pinctrl_bcm2835/parameters/persist_gpio_outputs` says
    `Y`: as understood (not tried), a pin that a program drove through
    the kernel keeps its level when the program is gone. So no way of
    driving the pin puts the light out by itself when the program dies.
  - The board's own LEDs are `ACT` (it follows the card, `mmc0`) and
    `PWR` in `/sys/class/leds`. With root rights `ACT` could stand in
    for the light before a part is there. Not planned.
  - Kernel `6.18.60+rpt-rpi-v8`. Autostart was on.
- The software, as planned. No code was changed.
  - What lights it: `pinctrl set 24 op dh`, and `pinctrl set 24 op dl`
    puts it out. `pinctrl` comes with Raspberry Pi OS and sets a pin of
    the header directly. It counts by GPIO number, not by the place on
    the header: GPIO24 is pin 18, and the header's pin 24 is GPIO8. `op
    dh` makes the pin an output and high in one step, and the pin keeps
    its level after the command has ended.
  - Why that and not a Python library: the code knows its hardware
    through the Pi's own programs (`arecord`, `aplay`), it costs no
    import in every run, and a PC simply has no `pinctrl`. `gpiozero`
    and `lgpio` would be a third-party import that Windows cannot do
    (the treatment `curses` gets).
  - `robot/light.py`, new, standard library only: on and off by running
    that command. Nothing happens where there is no `pinctrl`. A light
    that cannot be switched is said once and never ends the listening.
    The pin is a constant, and the environment can name another pin or
    none (as `ROBOT_MIC_DEVICE` overrules the microphone).
  - `robot/handsfree.py`: the segmenter says when it is ready (the
    lead-in over, the floor set). The ear gets a first state `opening`
    and is `listening` only from then on. It switches the light itself,
    in `_listen`, where its state changes.
  - Why in the ear and not in the two consoles: both make a
    `handsfree.Ear()` for every wait, so one change serves the chat and
    the interface, and the consoles look at the ear only every tenth of
    a second.
  - Only an ear that HAS the microphone touches the light. One whose
    start fails ("Device or resource busy") never does. One recorder can
    hold the microphone at a time, so two interfaces cannot fight over
    the light, and it needs no lock of its own. (Since 2026-12-10 such
    an ear goes on trying for some 15 s and touches the light only once
    one of its tries has a recorder running; the ear's own lock is for
    swapping the recorder, not the light.)
  - An ear that has the microphone puts the light out first: that
    clears a light left on by a run that died. In `stop()` the light
    goes out BEFORE the recorder is killed, while the microphone is
    still this ear's. It goes out as well when the thread ends for any
    other reason.
  - The ends, as the code is: `Interrupts` turns SIGTERM and a hang-up
    into a KeyboardInterrupt inside the wait, whose `finally` calls
    `ear.stop()`. So a shutdown, a killed tmux, STOP and Quit put the
    light out. After a spoken "bye" the ear has stopped before the
    goodbye: the Pi powers off dark. Only a process that dies while it
    listens (`kill -9`, a crash) leaves the light on, until the next ear
    opens or the Pi restarts. (Since 2027-01-01 the watch ends its
    conversation with SIGUSR1, its word that nobody is there: a
    KeyboardInterrupt inside the wait as well, so the listening light
    goes out the same way. The run then remembers the conversation
    before it closes, and the busy light is on for those seconds, as
    after any conversation that ends: see "The watch", "What the watch
    ends is remembered then and there".)
  - `robot/tui/app.py`: `EAR_NOTICES` gets a line for `opening`, so the
    bottom line stops saying "Listening" too early. The wording is the
    owner's to approve; suggested was " Opening the microphone... ".
    The chat's `(listening: speak, or type)` line was left as it is in
    the plan.
  - Tests: `tests/__init__.py` switches the light off for every test, as
    it does the power-off. On the stand-in recorder: dark for the first
    ten chunks, on after the eleventh, on while hearing, off before the
    transcribing is called, on again after a piece without words, off
    after `stop()`, off when the recorder ends by itself and while the
    ear starts it again (on after the new one's lead-in), and never
    touched by an ear that cannot start. For `light.py`: the command,
    nothing without `pinctrl`, and a failing command raises nothing.
  - A second step, if wanted: `microphone_listen` lights the same light
    for the seconds it keeps. It throws its first second away too
    (`hearing.LEAD_IN_SECONDS`), and `hearing.record` would have to read
    the sound as it comes instead of all at the end.
  - Thought of for later: a flicker while the state is `hearing` (the
    ear's loop turns every tenth of a second, and one call takes 4 ms).
    It would show at once whether a voice is picked up, which was never
    measured for the owner's (above). Or a second light on GPIO25.
- The order suggested:
  1. The circuit built and wired, with the Pi off. With autostart on,
     powering up starts the owner's run (see "Starting by itself").
  2. By hand at the Pi's prompt, before any code: `pinctrl set 24 op dh`
     lights it, `pinctrl set 24 op dl` puts it out, and `pinctrl set 24
     ip` leaves the pin as it was. That settles which way round the
     transistor goes (weak or dark: turn it; the LED goes by its long
     leg), how bright the light is and where it sits.
  3. The code and its unit tests on a PC.
  4. On the Pi in a scratch copy, in a tmux of the check's own. A
     session cannot see the light, but it can read the pin (`pinctrl get
     24`), with or without an LED on it: the pin's level logged against
     the ear's state. Then a paid hands-free chat on Haiku with the
     speakers as the person, as in the checks above, and only when no
     run is in progress.
  5. Commit, push, deploy. An interface that is open keeps the old code
     until it is started again.
- What it does not do: it does not shorten the wait, it shows it. How
  far apart the robot's last word and the light are can be measured once
  it is built.
- Not decided on 2026-12-04, and the owner's to decide: the place
  (suggested: beside the webcam); steady only, or the flicker as well
  (suggested: steady first); whether `microphone_listen` lights it too;
  the wording of the bottom line's new state.
- Built (the code, 2026-12-15): the light is named in `CLAUDE.md`
  ("Target device", "Running and testing", the standing rules),
  `docs/claude/layout.md` and `README.md` ("Starting a chat",
  "Hands-free", "Settings in the environment", "Files", "Setup on the
  Pi"). Of the four points not decided: the bottom line's wording is the
  suggested one, steady only, `microphone_listen` does not light it; the
  place is the owner's as they wire it.

## The busy light

Asked for by the owner on 2026-12-28, and the code written that day: "I
would like to add a Red LED to the robot (i guess it would be wired
analagously to the existing green LED). I want it to be RED ONLY while the
Agent (JustChat) is processing a prompt from the user, it should turn off
after the AI has replied, (and then as usual the Green LED will go on to
indicate listening). This will indicate thet the robot is doing something
(ie. processing a request - and not just not running etc.)". The LED was
wired by the owner by 2026-12-29 and tried that morning: the last point of
this section, after the wiring that had been suggested.

- What it shows, in a conversation that starts with Hands-free on:

  | The robot | Busy light (red) | Listening light (green) |
  |---|---|---|
  | has its place and starts (the API library loads, the memory is woken), thinks, uses a tool, says its reply | ON | off |
  | waits: opens the microphone and lets it settle, a good second | off | off |
  | listens, or hears somebody speak | off | ON |
  | has what was said turned into words | ON | off |
  | found no words in it, and listens on | off | ON |
  | has been told to end: says goodbye, remembers, logs its cost | ON | off |
  | has ended, or no conversation that listens is running | off | off |

- Whose it is. A run that is a conversation (Convo on) with Hands-free on
  AS IT STARTS (`Agent.shows_busy`, decided at the top of `Agent.run`, as
  `speaks_replies` is in `_freeze_run`). That is the run that holds the
  lock of the one conversation that listens (`robot/single.py`), so there
  is one such run at a time and the light has one owner. A typed
  conversation, a single task, a dry run, a child run and a run whose box
  is ticked later never touch it; the box cleared later leaves it on
  duty.
- Where it is switched, four places and no more (three until the evening
  of 2026-12-29, when the first was added: the last point of this
  section):
  - `main.lit_from_the_start`, around what is left of a start once the
    run has its place and its task: on before the wait for the API
    library, and out when the run has ended, which is what puts it out
    where no run came to be. The chat (`robot.main`) and the interface's
    `Runner` both start a run through it.
  - `Agent.run`: on before anything else of the run (the memory's waking
    and the first call take seconds) where it is not lit already, and off
    in the `finally`, after `_end_run` and BEFORE `power.power_off`.
  - `Agent._ask`, through which the run's three waits go
    (`_next_convo_message`, `_do_user_prompt`, `_serve_pool_requests`):
    off before `console.ask`, on again with whatever comes back.
  - The ear of each of those waits (`handsfree.Ear(busy=True)`, which
    `Console._open_ear` makes when the run has set `console.shows_busy`):
    on with the state `working`, right after the listening light is put
    out, and off again when no words were in the piece. Once words have
    been handed over (`_handed`) it leaves the light on, in `stop()` as
    well: the run takes the words and puts the light out itself at its
    next wait. An ear stopped while it works out words that nobody will
    take (a typed reply or STOP came first) puts it out.
- `robot/light.py` since then: a class `Light` (its GPIO number, the
  variable that names another, and why it failed), and two of them,
  `light.LISTENING` (GPIO24, `ROBOT_LISTEN_LIGHT_PIN`) and `light.BUSY`
  (GPIO25, `ROBOT_BUSY_LIGHT_PIN`). The module's own `PIN`, `pin()` and
  `switch()` are gone: the ear calls `light.LISTENING.switch`. A light
  that cannot be switched is left alone from then on, each by itself; the
  run says so in a warning ("The busy light cannot be switched (...). The
  run goes on without it."), or the ear in its note.
- Decided by the session, and the owner's to overrule (told in the reply
  of that day):
  - The name, "the busy light".
  - GPIO25, the header's pin 22. The plan of 2026-12-04 had kept it "for
    a second light": it is on the other side of pin 20, a ground, from
    the listening light's pin 18.
  - It is lit for the run's own first turn too, before anybody has said
    anything (the instruction's text is the first prompt), and while the
    run is wound down after the conversation's end. The owner's words
    were "RED ONLY while the Agent (JustChat) is processing a prompt from
    the user": taken as "while the conversation's run works", so that a
    robot that is starting up, or remembering, is not taken for one that
    is not running.
  - On while a reply is said, off when it has been said ("it should turn
    off after the AI has replied").
  - Not by the instruction's name: every conversation that starts with
    Hands-free on shows it, `JustChat` or not.
- What it does not do. Between the red going out and the green coming on
  both are dark for a good second: the microphone is settling (see "The
  listening light"). A program that is killed while it works (`kill -9`,
  a crash) leaves it on, until the next conversation that listens comes
  to its first wait or the Pi restarts: the pin keeps its level (see
  `persist_gpio_outputs` in the plan above). SIGTERM, a hang-up, STOP and
  Quit end the run in order and put it out.
- Tests (2026-12-28). `tests/__init__.py` sets `ROBOT_BUSY_LIGHT_PIN=none`
  beside the listening light's. `tests/test_light.py` (13, were 9): both
  lights' pins and commands, and that one failing leaves the other.
  `tests/test_handsfree.py`: `TheBusyLightAtTheEar` (6), one more in
  `TheListeningLight` (8), `TheBusyLight` (12: the run's side, with the
  light's switch a stand-in that notes how many calls had been made) and
  `TheEarOfARunThatShowsItsWork` (1). `tests/test_header_picture.py`
  holds both lights' pins to the picture. Eleven faults were put into a
  scratch copy on purpose, one at a time (no off for a wait, no on after
  it, left on at the end, not lit at the start, a typed conversation
  lighting it, the ear putting it out after the words, the ear never
  lighting it, a stopped ear leaving it on, every ear lighting it, the
  console not telling the ear, both lights on one pin): each was noticed.
  2,546 tests pass on the desktop (192 skipped), and 2,582 in a
  scratch copy on the Pi 4 (4 skipped, 89 s).
- Tried on the Pi 4 that day, in the scratch copy, with no run in
  progress and NO sound: a script fed over stdin ran one real
  conversation on Haiku ($0.0003, three calls) with the real `Agent`,
  the real `Ear` and the real GPIO25, which has nothing on it yet. The
  ear's sound came from a stand-in recorder at real pace, its words from
  a stand-in for the service (0.8 s), and a reply was "said" by a
  stand-in that waits 1.5 s. GPIO23, a free pin, stood in for the
  listening light, so the owner's LED on GPIO24 was not touched. Both
  pins were read with `pinctrl get` every 20 ms:
  - 0.33 s: the run starts, busy on. It stays on through the first call
    and the 1.5 s of "speech".
  - 3.25 s: the first wait begins, busy off. 4.30 s: listening on.
  - 7.73 s: listening off and busy on in the same reading (what was said
    is taken). The words came at 8.51 s; busy stayed on through the call
    and the "speech", to 11.01 s, when the next wait began.
  - In the second wait a piece without words: busy on at 15.51 s, and
    off, with listening on again, at 16.31 s.
  - Then "Bye.": busy on from 19.22 s, through the goodbye's call and its
    "speech", "Conversation ended." and the cost log's line, and off at
    22.96 s. The stand-in for the power-off (`pinctrl get 25 >` a file,
    set before anything of the program was imported) ran after that and
    read the pin low.
  - Both pins were put back as found (`ip pd`) and the scratch folders
    removed. Nothing of the owner's was used: a data folder of its own,
    no memory, every tool blocked, no microphone, speaker, camera or
    servo. The watch was on throughout.
  - Not tried: the light itself, which is not wired; the real microphone
    and speakers with it; the interface (its console makes the ear the
    same way, in `Console._open_ear`, and its tests pass).
- For a check: a conversation with Hands-free on switches GPIO25 whatever
  its data folder, so one that is not about the light names
  `ROBOT_BUSY_LIGHT_PIN=none` (the rule is in `CLAUDE.md`, "Paid
  checks").
- The wiring suggested, as the listening light's (see "The plan
  (2026-12-04)" above), with a transistor of its own:

  | From | To | What it is |
  |---|---|---|
  | the breadboard's + rail (5 V, from the Pi's pin 4) | a 220 Ohm resistor, then the LED's long leg | The LED's power |
  | the LED's short leg (the flat side of its rim) | the transistor's collector | The transistor opens and shuts the LED's way to ground |
  | Pi's pin 22 (GPIO25) | a 2.2 kOhm resistor, then the transistor's base | The pin opens the transistor when it is high |
  | the transistor's emitter | the breadboard's - rail (the Pi's pin 6) | Ground |

  - A red LED needs about 1.8 to 2.0 V (a typical figure, as remembered,
    not measured): 220 Ohm gives it about 14 mA from 5 V. 150 Ohm, the
    listening light's, gives about 20 mA, the usual limit: not less than
    that.
  - Pin 22 is the 11th pin of the row at the board's edge, counted from
    the SD card's end: two further along than the listening light's pin
    18, with pin 20 (a ground, free) between them.
  - 5 V goes to the LED's resistor and nowhere else, as with the first
    light: 5 V on a GPIO pin can destroy the pin or the Pi.
  - By hand at the Pi's prompt, with no conversation running: `pinctrl
    set 25 op dh` lights it, `pinctrl set 25 op dl` puts it out. Weak or
    dark: the transistor is the wrong way round, or the LED is.
  - When it is wired: the picture's ring on pin 22 becomes a disc, and
    the row in "The header's pins" and the README's words change with it
    (the rule in `CLAUDE.md`, "Conventions"). Done on 2026-12-29.
- Wired, and tried on the Pi 4 on 2026-12-29. The owner, that morning:
  "The red LED is wired, try it out". Which resistor and which transistor
  went in was not told, and no session has seen the wiring.
  - The Pi was off at first (`ssh pi` timed out and its name did not
    resolve, twice); the owner started it ("RESTARTED ROBOT, CONTINUE").
    Up since 07:41:52, autostart off, the watch on, `throttled=0x0`.
  - The owner's own conversations were the trial. The watch started
    `JustChat` for them four times in that first quarter of an hour (the
    first is named `..._073854`, from before the clock was set), so the
    session's script for the light by hand stopped twice on a run in
    progress, as it must, and the two pins were read instead, nothing
    set: `pinctrl get 24,25` about every tenth of a second, with whether
    an `arecord` was running and whether a run's record was there.
    GPIO25 was an output already at the first look, 07:43:51: the first
    of those conversations had switched it, as it seems (its file was
    last written at 07:42:43).
  - `JustChat_2026-12-29_074610` (nine calls on Haiku, six spoken
    messages), 100 s read from 07:48:19, at its eighth call:

    | Time | Red | Green | What the run was doing |
    |---|---|---|---|
    | 07:48:19.66 | ON | off | The reading begins: the reply to what had just been heard |
    | 07:48:24.92 | off | off | The wait begins, the microphone opens |
    | 07:48:27.56 | off | ON | Listening, 1.14 s after the microphone had opened (it had been closed and opened once more for a turn of the head) |
    | 07:48:30.36 | off | off | The microphone closed for the next turn of the head |
    | 07:48:32.61 | off | ON | Listening again, 1.12 s after it opened |
    | 07:48:35.58 | ON | off | "Stop" had been said: green out and red on in one reading, the ear working out the words |
    | 07:48:36.05 to 07:48:50.30 | ON | off | The goodbye and its saying, "Conversation ended.", the remembering (a call to Sonnet with 15,097 tokens in), the cost log's line: 14.8 s of red |
    | 07:48:50.40 | off | off | A tenth of a second after the run's record was gone |

    Never both, and no red while the robot listened: the table at the
    top of this section, row for row, with the real microphone, the
    speech service and the LED on the pin.
  - What the owner saw, in that conversation's own record (their words
    as the speech service heard them): "Well, I'm just testing the red
    and green LEDs, and they seem to be working fine with you." So the
    lamp lights. No session can see it: the lights are not in the
    camera's view as far as is known (see "The listening light",
    "Built"), and the head is not a check's to turn.
  - The robot's own try, in the same record. It offered to "light the
    red one again for a second", the owner said yes, and its shell tool
    ran `pinctrl set 22 op dh; sleep 1; pinctrl set 22 dl`. That is
    GPIO22, the header's pin 15, which has nothing on it: it took the
    header's pin number for the GPIO number. The owner then said "Yeah,
    the red one lit", and it had: the run itself lights it while it
    works on a message, that one included. GPIO22 is an output, low,
    since then (read at 08:05), until the Pi next starts. Left as it is,
    and the owner told. Whether the robot is to know its lights' pins at
    all (the light is the run's own to switch, by the owner's word of
    2026-12-28) is the owner's to say: nothing was changed for it.
  - `JustChat_2026-12-29_075050` (one call, nobody answered), read from
    07:53:20: green on, red off and the microphone open for 64 s on end,
    nobody being in view and the head still. At 07:54:24.79 the
    microphone closed, green went out with it, and at 07:54:25.53 the
    run's record was gone: the watch had ended the chat (`ended the
    chat: nobody for 1 min`, a SIGTERM). No reading had red on. By the
    code it is lit once the wait has ended, for the winding down, and a
    run that was stopped has little to wind down (nothing is remembered
    then, the cost log's line is written): less than the tenth of a
    second between two readings, as it seems.
  - `JustChat_2026-12-29_075630`, 150 s read from 08:00:31: green on,
    red off, the microphone open, and not one change in 1,438 readings.
    The robot waiting, the owner in view and saying nothing.
  - By hand at 07:54:28, when no run had been in progress for 3 s (the
    script waits for that, and gives the pin up to a run that begins):
    - Is the circuit on the pin: as an input with its own pull-up
      (`pinctrl set 25 ip pu`), GPIO25 reads `lo`. GPIO23, the header's
      pin 16, with nothing on it, reads `hi` the same way (and was put
      back to `ip pd`). The pin's pull-up is some 50 kOhm (a typical
      figure, as remembered), and cannot lift a pin that a transistor's
      base holds at about 0.7 V through 2.2 kOhm. So something on pin 22
      leads to ground as the base's resistor and the transistor do: the
      wire is on the right pin. It does not say that the LED lights, nor
      which way round the transistor is. (The lamp may glow for that
      moment: the pull-up gives the base some 50 uA.)
    - Three flashes: `op dh` at 07:54:28.94, 07:54:32.15 and
      07:54:35.43, each for 2.2 s. The pin read `hi` each time and `lo`
      after. Left an output and low, as the program leaves it.
    - `throttled=0x0` after it, 50.6 degrees.
  - What it cost: nothing. No paid call, no sound, no photo and no
    servo of the session's.
  - Not done: a conversation read from its first moment (each reading
    began after its conversation had). And where the robot speaks: the
    first two readings looked for a second `aplay` and never found one,
    because the silence service's player is not called `aplay` but
    `amp-silence` (see "Sound"). A robot that speaks is ONE `aplay`;
    the third reading looked for that, and nothing was said in it.
  - For a check of a light by hand with the watch on: while the owner is
    at the robot, `~/robot-data/runs` fills by itself, a `JustChat` for
    every time they come into view. Wait for the folder to have been
    empty for some seconds, look again before every switch, and leave
    the pin to a run that begins.
- Lit from the moment the run has its place, since the evening of
  2026-12-29. The owner: "Make sure the red led goes on the moment
  JustChat (or whatever instruction) starts running. Ie. when it is
  loading memory and system instruction etc. until it finishes the first
  greeting."
  - What was found. `Agent.run` lit it before anything else of the run,
    so the memory's waking, the prompt, the first call and the saying of
    the greeting had it on. What had it dark was the time BEFORE a run
    can be made: the API library is loaded first, and `from robot.agent
    import Agent` waits for it.
  - Measured on the Pi 4 with the code as it was deployed (`ff145af`):
    one start as the watch makes it, `ui.sh -l "ZZ Start" --headless
    --session zz1 --hands-free`, in a data folder and a tmux of the
    check's own, on Haiku with memory on, silent and deaf (`XAI_API_KEY`
    set to nothing), with GPIO23 for the busy light and the pin read
    about every 20 ms. Seconds after `ui.sh` was called:

    | What | Before | With the change (a scratch copy) |
    |---|---|---|
    | The program begins (`ui.sh` has asked `--can-start` and made the tmux session) | 0.48 | 0.68 |
    | The run has its place: the lock of the one that listens is taken | 0.79 | 1.03 |
    | THE BUSY PIN GOES HIGH | 4.30 | 1.05 |
    | The run begins: its chat's file and its record are there | 4.41 | 4.75 |
    | The first wait: the pin goes low | 5.62 | 5.98 |

    So the light was dark for the first 4.3 s of a start, 3.5 s of them
    after the run had its place, and is now on 0.02 s after that. By
    themselves, timed three times each: Python 0.04 s, the interface's
    own modules 0.34 s, `ui.sh`'s question (`--can-start`) 0.35 s, and
    the API library (`import robot.agent`) 4.12 s. The scratch copy's
    first two figures are larger because nothing of it was compiled yet.
  - What changed. `main.lit_from_the_start(console, settings, held,
    dry_run)` is a `with` around the wait for the library, the making of
    the `Agent` and the run. It lights the light and tells the console
    (`console.shows_busy = True`) for a run that holds the lock of the
    one conversation that listens (`held.listens`, from `single.begin`),
    is a conversation and has Hands-free on; never in a dry run. At its
    end it puts the light out and takes the word back.
  - `Agent.run` takes the light as it finds it: with the console saying
    that it is lit, the run does not switch it a second time
    (`_busy_on`), and where the Hands-free box was cleared in the
    seconds between (the run is then a typed one) it puts it out at
    once. A run made with nothing lit before it is as it always was.
  - Where in a start. In the chat right after `single.begin`. In the
    interface's `Runner._run_settings` after the task is known: an
    instruction without a saved task waits for one first, listening, and
    the light is out for that wait as for any (its ear is one that does
    not show work: no run has begun). No key and a refused start come
    before it and light nothing.
  - Why there and not sooner. The light has one owner, the run that
    holds the lock: a program that lit it before it had the lock could
    light or put out the light of the conversation that is running.
    From the program's first line to the lock is 0.3 s, nearly all of it
    Python loading the interface's modules. What stays dark is that and
    `ui.sh` before it: 0.8 s from the watch's `start_chat` in the
    checkout. NOT done, and the owner told: the watch lighting it as it
    decides to start a conversation. It would save those 0.8 s, by a
    second program switching the light with no lock, and a start that
    then failed would leave it on.
  - "(or whatever instruction)" was read as every conversation that
    listens, whatever its instruction, as before (the session's reading,
    the owner's to overrule). A typed conversation, a single task, a
    child run and a dry run still never touch the light.
  - A light that cannot be switched is said once, by whichever switches
    it first, in the same words (`light.BUSY_FAILED`).
  - Tests: `LitFromTheStart` in `tests/test_main.py` (8: the order of
    place, light, the wait for the library, the run; typed, a single
    task, unattended, a dry run, a refused start; a run that breaks or
    cannot be made; a light that fails; and who is lit at all) and in
    `tests/test_tui_app.py` (9: START and a headless start; the ear of
    the first wait; typed and a single task; the wait for a task; no key
    and a refused start; the box cleared while the library loads; STOP
    while it loads; a run that cannot be made), and 4 more in
    `TheBusyLight` (`tests/test_handsfree.py`): the run's side. Sixteen
    faults were put into a scratch copy on purpose, one at a time (never
    lit, lit whoever holds the place, for a single task, whatever the
    box says, in a dry run, the console not told or left told, not put
    out at the end, a failing light not said, either program not
    lighting it, the interface lighting it while the task is asked for,
    the run switching it again or taking it for lit, the box cleared and
    the light left on, the run not hearing that it is lit): each was
    noticed. 2,640 tests pass on the desktop (193 skipped) and 2,676 in
    a scratch copy on the Pi 4 (4 skipped, 92 s).
  - What the two starts cost: one call on Haiku each, $0.0002, their
    lines appended to the owner's cost log. No sound, no photo, no
    servo; GPIO23 was put back as found (`ip pd`), and nothing of the
    checks is left on the Pi. The watch was on throughout, nobody in
    view.
  - For a check that times a start: the lock file is written in the
    moment the lock is taken, so its time is that moment; a program's
    own start is in `/proc/PID/stat` (field 22, in hundredths of a
    second since the Pi started); and a start that ends with SIGTERM
    while it waits shows the pin high for some hundredths of a second
    once more, the winding down.
  - Deployed at 18:16 (`86a70cb`), with no run in progress, nobody in
    view and no program of the robot running: the 468 tests of the
    chat's and the interface's start, hands-free, the lights, the
    launchers, the locks and the agent pass in the checkout, none
    skipped, and the scratch copy is gone.
  - The same start with the deployed code, silent as before (18:20): the
    program at 0.44 s, the lock at 0.77 s, THE PIN HIGH at 0.80 s, the
    run at 4.52 s, the first wait and the pin low at 5.89 s.
  - And once with the voice (18:21): the check's instruction told to say
    "This is a short test of the red light.", the speech key as the
    checkout's `.env` has it, and a microphone that does not exist
    (`ROBOT_MIC_DEVICE=zz-none`: the recorder ends at once, and the
    screen says "The microphone is not working: trying again..."). At
    each reading of the pin the processes were read for an `aplay`:

    | Seconds | What |
    |---|---|
    | 0.44 | The program begins |
    | 0.77 | The lock is taken |
    | 0.80 | THE PIN GOES HIGH |
    | 4.50 | The run begins |
    | 6.49 | `aplay` runs: the robot says its sentence |
    | 8.74 | `aplay` has ended, and the pin is low in the same reading |

    So the light was on for 7.9 s on end, from the start to the last
    word of the greeting. Ended with SIGTERM two seconds into the wait:
    high once more for 0.03 s, the winding down.
  - What these two cost: $0.0002 and $0.0001 at Anthropic (the second
    read the first's prompt from the cache), their lines appended to the
    owner's cost log, and one sentence of 38 characters at xAI. One
    sentence through the speaker, at the level as found (38, -12 dB).
    `runs` was empty before each start (the check stops otherwise), the
    watch on, nobody in view. Nothing is left: GPIO23 is `ip pd` again,
    no tmux server, no recorder and no player, the checkout clean.
  - NOT seen: the LED itself (GPIO23 stood in, so that a conversation of
    the owner's that began meanwhile had the real light to itself), and
    a start by the watch's own look, with the owner's `JustChat` and its
    memory. That is the same program through the same command. Real
    ones have run since, the first at 20:45:45 that evening; nobody read
    the pin as they started, and the owner has said nothing of the light
    since.
  - One thing more is in front of the light since later that evening:
    the watch starts the conversation in a unit of its own (see "The
    watch", "In a unit of its own"), which adds 0.02 to 0.05 s to the
    0.8 s before it.
