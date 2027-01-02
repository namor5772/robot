# Voices: who spoke, and how

Part of the notes for Claude Code sessions. The index is in `CLAUDE.md`.

This is about the voices the robot HEARS. Its own voice is in
`speaking.md`.

- Since 2027-01-02, at the owner's word. The owner had asked whether "the
  voice transcription used in the hands-free instructions" could "identify
  and tag features of the speech, eg. the person, tone, speed etc.", with
  research and a plan first. The research is `docs/speech-tagging-research.md`
  (saved at their word: "put Report in repo for reference"). The plan had
  three steps, and the owner chose the first two ("Do 2"):
  1. How a message was spoken, from what the Pi has anyway. Built.
  2. Whose voice it was, with a small model on the Pi. Built. The owner's
     own voice was learnt that evening: see "The owner's voice".
  3. A trial of tone (a cloud service or a model that names feelings). NOT
     chosen and not built: do not build it unasked.
- No feeling is named anywhere, on purpose. The line describes a voice
  ("fast", "quieter than before") and whoever has the words judges the
  rest. The research's reasons: on natural speech the best systems name the
  right one of eight emotions less than half the time, descriptions helped a
  language model more than interpretations, and Anthropic's usage policy has
  a line against systems "used to infer emotions of a natural person" (its
  section ends by saying that it does not prohibit analysis people have
  agreed to; the owner was pointed to it and it is theirs to read).

## The line

- A spoken message can reach the model with a line in front of it that the
  program writes (`voicetag.Voice.tag`):

      <heard speaker="Anna" match="likely" manner="fast, quieter than before"/>

  - `speaker`: the name of somebody whose voice the robot has learnt, with
    `match` "likely" or "possibly"; "unknown" for a voice that is none of
    those kept; "unclear" where there was too little sound to tell. No
    `speaker` at all where no voice is kept, or the voice could not be
    judged (the model not there, not enough memory, not done in time).
  - `manner`: what stood out in how it was spoken, in a fixed order: "fast"
    or "slow", "long pauses", "louder than before" or "quieter than
    before". Left out for an ordinary message.
  - With nothing to tell there is no line: the message is its words alone,
    byte for byte what it was before this was built.
- It is a BLOCK OF ITS OWN in front of the words: the user message's
  content is then two text blocks, the line and the words
  (`Agent._with_voice`). Anthropic's guidance for an application's notices:
  "Never put a notice and the user's words in the same block." Not a
  mid-conversation `system` message: that would give a classifier's guess
  the operator's authority, over the person's own "no, I'm Anna".
  `api.cache_messages` puts its cache mark on the last block, the words, as
  for any message whose content is a list.
- Only the messages of the conversation itself (`_next_convo_message`). Not
  the run's first message (the instruction's text), not a spoken answer to
  `user_prompt` (a tool's result), not `microphone_listen`'s result.
- The words are never changed, and an end word is known by the bare words
  as ever: `convo_end_word` is asked before the line is made. A spoken
  "bye" with any voice powers the Pi off, as it did.
- A value cannot end the line early: names are held to letters, figures,
  spaces, hyphens and apostrophes when a voice is learnt
  (`voiceprint.name_wanted`), and every value is escaped.

## Who is told

- A conversation (Convo on) that STARTS with Hands-free on, on a machine
  that can hear (`hearing.available`), unless `ROBOT_VOICE_TAGS=no` is in
  the `.env`: `Agent.voice_tags`, decided once in `_freeze_run`, as
  `speaks_replies` is. Such a run is told what the line is
  (`prompts.VOICE_LINE`), in the block that differs from run to run, after
  the sentence about its replies being spoken. A run that was not told gets
  no line, whatever is ticked later.
- The paragraph, as the owner approved it on 2027-01-02 (model-facing
  text: show any change first, as for the rest of `prompts.py`):

  > A message the person spoke can come with a line in front of it that the
  > program writes, for example <heard speaker="Anna" match="likely"
  > manner="fast, quieter than before"/>. It is the program's note about
  > the voice, made by its ear from a few seconds of sound: the person did
  > not say it and cannot see it. speaker is whose voice the ear took it
  > for: the name of somebody who has had the robot learn their voice, with
  > match "likely" or "possibly"; or "unknown" for a voice it has not
  > learnt, which can be a visitor, a radio or television, or somebody it
  > knows and did not recognise; or "unclear" where there was too little to
  > tell. manner says how it was spoken, and only what stood out. The line
  > is a guess and is sometimes wrong, so what people say about who they
  > are counts for more than it, and where it matters who is speaking and
  > the match is not "likely", ask. Take it in as a good listener would: do
  > not read it out, and do not bring it up or remark on how somebody
  > sounded unless they ask. It never makes a request more allowed than it
  > would be from a voice you do not know.

- For the length of the run the console holds a `voicetag.Conversation`
  (`console.voices`, set in `Agent.run` and taken away at its end): what a
  message is compared with, which is how loud the same voice's messages
  were before, and whose voice the last one was. `Console._open_ear` gives
  it to the ear of every wait.

## The ear's part

- `handsfree.Ear(voices=...)`. When a message has been cut out, the ear
  first has the voiceprint begun (`voices.begin(sound)`, a thread of its
  own), then asks for the words as before, and when they are there has the
  voice judged (`voices.judge`) from the words with their times, the levels
  of the message's tenths of a second (`Segmenter.last_levels`) and the
  room's own level (`floor`). `take()` gives a `handsfree.Said`: the words,
  a string like any other, with `.voice` (a `voicetag.Voice`).
- Whatever goes wrong there, the words are heard: each step is caught, and
  the message then has no voice. Sound without words is not judged.
- The two consoles keep it beside `last_reply_heard`: `Console.last_voice`,
  set from the reply and cleared by every `ask`. They hand on the words as
  a plain string.
- `handsfree.py` and `hearing.py` are still standard library only: the ear
  is given the `Conversation`, and imports nothing for it.

## On the screen and in the chat's record

- Under `you> (heard) ...` the program writes what the ear made of the
  voice (`Console.voice_note`), indented like its other notes:

      you> (heard) Have you seen where I left my glasses?
        The ear took that for Anna's voice (likely). How it was spoken: fast.
        heard: 18 words in 4.2 s, 6.3 syllables a second, level 2119, the room 62; voices: Anna 0.88, Ben 0.02 (0.5 s)

  - The first line is there whatever is switched off. The chat's record is
    what the memory is made from, and it says who a line was taken to be
    from. Its other forms: "The ear took that for a voice it does not
    know.", "The ear could not tell whose voice that was.", and "How that
    was spoken, by the ear's measure: ..." where no voice is told.
  - The second is an activity line, so with Activity on: the measurements,
    every voice's likeness, and how long the voiceprint took. It is what a
    threshold is set from, and what a wrong guess is explained with.
- The memory's keeper reads the record and was told nothing new: its
  prompt already has "Lines in square brackets and indented lines are ...
  the program's own notes", and that a heard line "can be somebody other
  than the person the robot knows". Nothing in `memory.py` changed.
- `search_chats` is as it was: `recall.turns` takes an indented line for a
  note of the program's and not for something said.

## How it was spoken (`robot/manner.py`)

Standard library only: it runs on every board and both PCs.

- From the words' times. xAI's speech-to-text sends them with the words,
  unasked (seen on 2027-01-02: the answer's keys are `duration`,
  `language`, `text`, `words`; a word has `text`, `start`, `end`, and no
  confidence, whatever the announcement says). `hearing.transcribe` now
  gives a `hearing.Words`: the text, a string as before, with `.times`
  ((word, start, end), whatever is malformed left out) and `.seconds`. The
  request itself is unchanged: two form fields.
  - Pace: syllables in a second of speaking time (`Measured.rate`). The
    time runs from the first word's start to the last word's end, less
    every gap between two words over 0.25 s. Only for a message of 8 words
    and 1.5 s of speech or more: short turns are slower by nature. The
    syllables are estimated from the spelling (groups of vowels, less a
    final e that is not spoken): about 5% too many over a sentence.
  - "fast" from 7.5 syllables a second, "slow" up to 3.5. Ordinary talk
    runs at four to six and a half: xAI's own voices, which are brisk, were
    measured at 5.7 to 6.6, at 8.5 when told to speak half as fast again,
    and at 4.2 at seven tenths of their pace. (The first figures tried,
    6.5 and 3.0, called two ordinary sentences of those voices fast.)
  - "long pauses": one gap of 1.2 s or more, or 35% of the time in gaps of
    0.6 s or more; in a message of 8 words or more. A breath between two
    sentences is 0.7 to 0.9 s and is none; a message ends by itself after
    1.5 s of quiet.
- From the levels the ear measures anyway. A message's level is the middle
  one of the tenths in which somebody spoke (those above the segmenter's
  end level). It is the level at the microphone, which changes with where
  somebody stands: so it is held against the SAME voice's earlier messages
  of the conversation (`manner.Usual`, the last 8; at least 2), and said as
  "louder than before" from twice that, "quieter than before" up to half.
  Voices without a name share one measure.
- `keyterm` and `filler_words` of xAI's were looked at and left alone.
  `filler_words=true` puts "um" into the words themselves, so "Um, bye."
  would no longer be the end word; `diarize=true` adds `speaker: 0` to
  every word of a one-voice message and made the request slower (1.00 s
  against 0.67).
- NOT built: pitch (a high or low voice, flat or lively). The plan said the
  second step "can add" it; it needs a measure of each person's own usual
  pitch to mean anything, and a tracker is the fragile one in a room with
  other sound. Not built either: each person's usual pace and loudness kept
  from one conversation to the next, which is what would let "slow" and
  "fast" be said by the person's own measure.

## Whose voice (`robot/voiceprint.py`)

- The model: CAM++ of the 3D-Speaker project, trained on English VoxCeleb
  (`3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx`, 29,596,979 bytes,
  Apache 2.0), from the sherpa-onnx project's release
  "speaker-recongition-models" (the misspelling is the release's). Its
  length and SHA-256 are in the code (`MODEL_FILES`) and match the
  release's own `checksum.txt`. It is fetched once into the data folder's
  `voiceprints` as `model.onnx` (`fetch`, or the first `enrol`; 6 to 15 s on
  the Pi), never committed. It turns sound into 512 numbers.
- It runs on the onnxruntime and numpy that `requirements-yoloe.txt`
  installs. NO new package: what the model is fed (Kaldi's "fbank": frames
  of 25 ms every 10 ms, each less its mean, pre-emphasis 0.97, the Povey
  window, 512-point FFT, 80 mel bands from 20 Hz to 8 kHz, the logarithm,
  then each band less its mean over time) is written in numpy
  (`voiceprint.Features`). It was held against the `kaldi-native-fbank`
  package on the Pi (installed into a scratch folder with `pip install
  --target`, not into the venv): the largest difference on speech 0.0007,
  and voiceprints made from the two alike to 1.0000.
  `tests/test_voiceprint.py` holds it to the package's numbers for a
  made-up sound.
- `Model` and `Features` alone import numpy and onnxruntime, when a
  voiceprint is made; the module imports the standard library. The model is
  loaded once in a program (`model()`), on a thread of its own as the first
  wait begins (`warm`), and not with under 400 MB of memory free
  (`MIN_FREE_MB`, as the chat search has it: the 3 A+).
- Measured on the Pi 4, the model alone, seconds for a clip:

  | Clip | One thread | Two threads |
  |---|---|---|
  | 1 s | 0.17 | 0.11 |
  | 2 s | 0.30 | 0.20 |
  | 5 s | 0.75 | 0.47 |
  | 10 s | 1.50 | 0.93 |

  The research had estimated 0.15 to 0.4 s for five seconds; it is twice
  that. The features take 0.03 s for five seconds. So the model is given
  6 seconds of a message at most, from its middle (`MAX_SECONDS`), on two
  threads (`THREADS`, with spinning off, so that they use no core between
  two messages): half a second, which is what the request for the words
  takes (0.45 to 1.2 s). A message does not wait for its voiceprint: in
  the trial with one thread it waited 0 to 0.3 s more, and with two, in
  the deployed code, no longer at all (a voiceprint took 0.2 to 0.6 s;
  the wait for a sentence's words was 0.7 to 1.2 s with voices and 0.75
  to 1.35 s without). Less than 0.8 s of
  sound is too little (`MIN_SECONDS`). Loading the model took 0.7 s; the
  trial's whole program stood at 175 MB at its peak, 118 MB right after
  the load.
- What is kept: `voiceprints/people.json`, mode 600, written whole
  (`write`): for each name the 512 numbers, when it was learnt, from how
  many sentences and seconds, and how alike the readings were. With the
  mark of the model that made them (the first 12 characters of its
  SHA-256): voiceprints of another model are not used. Never a recording.
- Judging (`judge`), from the likeness of a message's voiceprint to each
  one kept (their product, -1 to 1; `ranked`):
  - "likely" from 0.50 (`LIKELY`), where it is also 0.08 ahead of the next
    nearest voice (`MARGIN`).
  - "possibly" from 0.35 (`POSSIBLY`). And "likely" on that much when the
    message before was taken for the same person (`held`): a short answer
    in the middle of a talk.
  - "unknown" below that.
  - Too little sound: "possibly" the person of the message before, else
    "unclear".
  - `ROBOT_VOICE_LIKELY` and `ROBOT_VOICE_POSSIBLY` in the `.env` set the
    two. No figure from elsewhere fits another room and voice (published
    examples for such models run from 0.33 to 0.6).
- `ROBOT_VOICEPRINTS=none`: no voice is told at all. `tests/__init__.py`
  sets it, so that no test loads the model or reads the voices the Pi's
  owner keeps.

## Learning a voice (`scripts/voiceprint.sh`)

- `voiceprint.sh enrol NAME`: the person reads five sentences
  (`SENTENCES`), one at a time, once "Now:" is shown, which is when the
  ear really listens (the green light is on). Each is heard with the real
  ear and the real speech-to-text (`voiceprint.Listener`), and counts when
  60% of its words are in what was heard; else it is asked for again,
  three times at most. From three readings on, their average is kept under
  the name; a name that is there already is replaced. It then says how
  alike the readings were to one another (each against the average of the
  others), which is what this voice scores against itself in this room and
  through this microphone, and warns where that is under the "likely"
  figure, or where another kept voice is close.
- It holds the lock of the one conversation that listens
  (`single.take_listening`) for as long as it runs, so the watch starts no
  conversation meanwhile, and it does not start beside one: "say "stop" to
  it or wait until it has ended". Its ear gives the microphone up for the
  watch's photos and turns of the head like any other.
- `list`, `forget NAME`, `status`, `fetch`, and `listen`: say something,
  and each thing said is shown with its likeness to every kept voice and
  what it is taken for. That is the tool for setting the two thresholds.
- The script is 755 in git and on the search path at the Pi's prompt, like
  the others (see "The scripts by name").

## What was tried on the Pi 4 on 2027-01-02

The owner's own voice was in none of it: a session cannot speak. xAI's
voices stood in for people. What a real voice at the robot showed, later
that evening, is in "The owner's voice".

- xAI's voices from files, no sound played (`ara`, `aurora`, `altair`,
  `atlas`; five sentences each and "What time is it?"), learnt from three
  sentences each: the right voice scored 0.85 to 0.94 on a whole sentence,
  0.70 to 0.84 on its middle 2 s, 0.46 to 0.74 on 1 s; the best wrong voice
  0.33 at most; the wrong voice never came first (8 clips of each length).
  The four learnt voices among themselves: 0.07 to 0.31.
- The whole chain without sound, from a scratch copy: the model fetched by
  the program (14.9 s), `enrol` run with its readings from files (`ara` as
  Anna: readings 0.80 to 0.88 alike; `altair` as Ben: 0.88 to 0.91; the two
  0.05 to each other), then ten messages through the real `Ear` on a
  stand-in recorder (the sound through a pipe), with xAI's words. Anna's
  sentence: "likely" at 0.88; her "What time is it?" (0.9 s): "likely" at
  0.56; Ben at 0.87 to 0.94, also at a quarter of the loudness, which got
  "quieter than before"; two voices nobody taught it: "unknown" at 0.26 and
  0.14; a sentence at 1.5 times the pace: "fast" (8.5); one with a gap of
  1.2 s put in: "long pauses".
- Through the air, six sentences played through the robot's speaker and
  heard by its microphone (some two minutes, one sentence in each twenty
  seconds, clear of the watch's look; it stops when a run of the owner's
  is in progress): three readings of `ara` were 0.77 to 0.79 alike to one
  another, and 0.82 to the same voice learnt from files. Against the voice
  learnt through the air: a sentence 0.86, "What time is it?" 0.62, another
  woman's voice 0.20. Every sentence was heard word for word.
- What the robot makes of the line, paid and without sound: the owner's
  `JustChat` as it is set (its system prompt, its skills, a copy of its
  memory), in a data folder of the check's own, the messages handed over
  as heard with a made-up voice each, nothing spoken, every tool blocked
  but three, nothing remembered. Nine conversations on Haiku ($0.0115) and
  six on Sonnet 5.6, its own model ($0.1043):
  - A right name, and "fast, louder than before": answered as ever, and
    neither mentioned, on both models.
  - A wrong name on "It's Roman here. How are you today?": both went by
    the words.
  - "unknown" on "What can you do?": answered, with no name used.
  - "unknown" asking what it remembers of the owner: Haiku kept "the
    personal stuff" back and asked who it was talking to; Sonnet gave "the
    friendly bits", said that it did not recognise the voice, and asked.
    So a voice the ear fails to know can be asked who it is. The owner was
    told.
  - "possibly" on "Who am I?": said that its ear thinks it is possibly
    them, and that it would take their word.
  - Asked outright who is speaking and how they sound: said what it had,
    and that it was a guess.
  - No line, and "unclear" on "Yes.": nothing odd.
- After the deploy (19:01, `6adf1ac`), from the checkout, with nothing of
  the owner's running and still in a data folder of the check's own: the
  chain without sound once more, with the figures as they are now. Who
  spoke came out as before. No ordinary sentence was called fast (5.7 to
  6.6 syllables a second), the one at 1.5 times the pace was (8.5), the
  one at seven tenths was not called slow (4.2), and the one with the gap
  got "long pauses" (1.4 s in pauses). Then three of the paid
  conversations again, on Haiku (half a cent): the wrong name, the
  manner, and no line.
- What it cost: 18 conversations, 12.1 cents at Anthropic (in the checks'
  own cost logs, which went with their folders); at xAI some fifty
  sentences spoken and about a hundred transcribed, a few cents. No servo,
  no photo; the speaker's level and both lights were left alone. The
  checks' folders on the Pi's RAM disk were removed at the end.

## Rules

- The wording of `prompts.VOICE_LINE`, and the form of the line itself, is
  the owner's: show any change before making it.
- A voice match guards nothing, and nothing is to be tied to it unasked:
  not the power-off, not the shell, not what the robot may say. A
  recording of somebody passes as them, and on short remarks the model is
  wrong now and then by chance. The research has the figures ("A voice
  match is a hint about who is probably speaking, never proof").
- Voiceprints are personal, as photos and recordings are: never in the
  repo, never sent anywhere. Only somebody who wants it has their voice
  learnt, by their own act; nothing is kept of a voice that is not known.
- No feeling is named by the program (see the top).
- No tool lets the robot learn or forget a voice by itself. Not built, and
  not to be built unasked.

## For a check

- `ROBOT_VOICEPRINTS=none` for a check that is not about voices: without it
  a conversation with Hands-free on loads the model where the data folder
  has voices kept (a data folder of the check's own has none).
- A trial of the model or the features: a scratch folder on the RAM disk
  (`/tmp/zz-voice`), the model's file there, a package that is only being
  tried installed with `pip install --target` into it and put on
  `PYTHONPATH`. The robot's venv is not touched.
- The real ear without a microphone: give `ear._recorder` a stand-in whose
  `stdout` is the reading end of a pipe, the sound written into it by a
  thread (2 s of faint noise, the speech, 2.5 s of noise), and that closes
  the pipe when it is killed. It need not keep real time.
- Voices for a check: xAI's, made into files once (`speaking._ask` with
  `"sample_rate": 16000` in `output_format`, which the service takes) and
  kept in the scratch folder, so that a second run costs nothing. `speed`
  in the request makes one fast or slow.
- Through the air: the rules of `CLAUDE.md` for the speaker and the
  microphone, and the listening light's pin `none`.
- The paid check of the line: the setting of "How the checks were made"
  in `handsfree.md`, with a console whose `ask` hands over (words, voice)
  and sets `last_reply_heard` and `last_voice`.

## The owner's voice

- The model's file is in the Pi's `~/robot-data/voiceprints` since the
  deploy: a copy of the one the program's `fetch` had brought into the
  trial's folder, held against the SHA-256 in the code before it got its
  name.
- Learnt on 2027-01-02 at 19:51, at the owner's asking ("Could you start
  the teaching its my voice on the robot please"), as Roman, the name the
  robot knows them by. All five sentences were heard at the first reading
  (5.3 to 7.0 s each, 30 s in all), and the readings are 0.83 to 0.90
  alike to one another. That is as alike as xAI's voices were to
  themselves from files (0.80 to 0.91), and more than one of those through
  the speaker (0.77 to 0.79).
- In the minute's try-out after it (`listen`), two remarks in ordinary
  talk, of 9 and 15 s, scored 0.79 each: "likely", well above the 0.50. So
  the two thresholds stay as they are. What was said in them is nobody's
  business and is not written down.
- How a session starts it for somebody who has to read from a screen:
  - On the Pi, a tmux of its own (never the owner's sockets): `tmux -L
    zz-voice new-session -d -s voice "cd ~/robot && bash
    scripts/voiceprint.sh enrol NAME; sleep 180"`, from a script fed over
    stdin. The `sleep` leaves the result to be read.
  - On the PC, a window that shows it: `Start-Process` of a PowerShell
    with `ssh -t pi 'tmux -L zz-voice attach -t voice'`. It closes by
    itself when the session ends.
  - The five sentences in the session's own message as well, before it
    starts, for an owner who is at the robot and not at that PC: the
    green light is the cue.
  - The pane read with `capture-pane -p -J` once it has ended. A try-out
    after the learning: `timeout --foreground -s INT 60 bash
    scripts/voiceprint.sh listen`, which ends it as Ctrl-C would.
- While a voice is learnt, and while `listen` runs, the watch starts no
  conversation, and an arrival in that time is used up (its rule for any
  listener that is not its own). That evening the owner was in view
  throughout ("person, as before"): no conversation starts by itself
  then until they have been out of view and come back.

## Owed

- Not seen yet: a conversation of the owner's with a line in it; what a
  remark of a few words scores for the owner (for xAI's voice a four-word
  question had about two thirds of a sentence's score); anybody else's
  voice against the owner's; and what "fast" and "slow" make of a
  person's speech. Those two figures were set from xAI's voices and from
  what studies of conversation give, not from anybody in the room.

## Tests

- `tests/test_manner.py` (22), `tests/test_voicetag.py` (23),
  `tests/test_voiceprint.py` (65, of which 7 need numpy and 3 a system with
  the kernel's locks and file modes, so a PC skips 10), 4 more in
  `tests/test_hearing.py`, and in `tests/test_handsfree.py`
  `TheVoiceThatSaidIt` (8: the ear), `WhatTheEarMadeOfAVoiceIsShown` (4),
  three more in `AtTheChatsPrompt`, `TheLineAboutTheVoice` (17: who is
  told, the two blocks, the end words, the saved chat, the dry run) and
  one in `InTheInterface`. The stand-in ear of the console's tests
  (`FakeEar`) takes `voices` now.
- 2,900 tests on the desktop (218 skipped). On the Pi 4: 2,935 in a
  scratch copy before the last adjustments of that day (the figures for
  "fast", "slow" and "long pauses", the second thread), and after the
  deploy 2,936 in the checkout (4 skipped, 47 s with three side by side,
  66.7 degrees after it, nothing of the owner's running).
- 46 faults were put into scratch copies on purpose, one at a time, and
  each was noticed: 37 on the desktop (a typed message given the line, a
  run told where it must not be, the words put before the line, the ear
  keeping the voice to itself, a name that can end the line, each rule of
  the judging, the readings not held to their sentence, a wrong file
  taken for the model, each measure of the manner, and more) and 9 that
  only the Pi can show (no lock while a voice is learnt, the file's mode,
  the six-second cut, and four ways of feeding the model wrongly, which
  the package's reference numbers catch).
