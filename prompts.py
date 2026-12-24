"""
prompts.py - the story and every AI prompt of the pipeline.

WHERE TO CHANGE WHAT
  a new video ............................ PART 1  the story
  faces, style, tradition, respect ....... PART 2  shared by several prompts
  how the story is told .................. PART 3  storytelling rules (steps 1 and 2)
  one single prompt ...................... PARTS 4 to 9, one block per prompt:

  PART 4  WRITING      SYSTEM, STEP_1 outline, STEP_2 script, FACT_CHECK
  PART 5  DIRECTING    STEP_3 scenes, STEP_4 characters, STEP_5 image prompts,
                       SCENE_CHECK
  PART 6  SOUND, EDIT  STEP_6 sound plan and effects, STEP_7 editing plan
  PART 7  PICTURES     CHARACTER_SHEET, SAME_PERSON_SHEET, OBJECT_SHEET, PLACE_SHEET, SCENE_IMAGE,
                       SCENE_WITHOUT_SHEETS, PICTURE_CHECK, REDRAW
  PART 8  ANIMATION    ANIMATION, CLIP_CHECK, FILM_CHECK (the finished video)
  PART 9  PUBLISHING   STEP_13 YouTube texts (search, titles, description, tags),
                       THUMBNAIL_PICTURE, STEP_15 the vertical Short
  PART 10 CORRECTIONS  REPAIR, TUNE, TOO_LONG

HOW A BLOCK WORKS
  NAME_VARIABLES fills the {curly names} of NAME_PROMPT right below it. The variables
  are sorted by where they come from. A value changed inside a block counts for that
  prompt only; a value changed in Part 1, 2 or 3 counts for every prompt that uses it.
  Your own variable: add a line to the block and write its {name} in the prompt.
  A literal curly bracket in a prompt is written twice: {{ or }}.
  Check your edits free of charge:  python pipeline.py --dry-run
"""


# #############################################################################
#   PART 1   THE STORY
# #############################################################################
# Change this for every new video.
# Not sure about a field? Write "as told in the source" and the AI follows the source.
TITLE = "कर्ण का महादान: कवच और कुंडल"     # also the name of the output folder

TOPIC = """\
Karna's greatest gift - Indra comes disguised as a poor Brahmin and asks for the divine armour and earrings that make Karna impossible to kill, and Karna gives them although he knows the trick."""

# The scripture, epic or regional tradition, as exactly as you know it. Versions differ:
# naming one keeps the AI from mixing them. The fact check compares the script with it.
SOURCE = "Mahabharata, Vana Parva (Kundala-harana Parva)"

# The key events in order. The more exact this is, the more faithful the story will be.
STORY_CONTEXT = """\
Karna was born with golden armour and earrings that protected him from death. He had vowed never to refuse a Brahmin who asked him for a gift after his worship of the Sun. Indra, father of Arjuna, planned to use this vow. Surya appeared to Karna in a dream as a Brahmin and warned him, but Karna would not break his word; Surya then advised him to ask for Indra's unfailing spear in return. Indra came disguised as a Brahmin and asked for the armour and earrings. Karna recognised him, asked for the spear, and received it with the condition that it could be used only once, against one enemy. Karna cut the armour from his own body without flinching and gave it away. The gods praised him, and he became known as Vaikartana."""

MAIN_CHARACTERS = "Karna, Indra (first disguised as an old Brahmin, then in his true form), Surya"
ERA_AND_PLACE = "Dvapara Yuga, before the Kurukshetra war: a riverbank at sunrise and Karna's chamber at night"
MORAL = "True generosity gives even when it knows the price."
TONE = "tense, noble and deeply moving"
AVOID = "blood, wounds or gory words; say plainly that he cut the armour from his own body, but show it only as light and gold coming away"                # anything this video must not show or say
GENRE = "Indian mythological storytelling"

# --- length and language
DURATION_MIN = 1                       # length of the video in minutes
SCENE_SECONDS = "6-8"                    # how long one picture stays on screen
SHORT_SECONDS = 40                       # length of the vertical Short, 20 to 60 seconds
LANGUAGE = "Simple Hindi in Devanagari script"
DIALOGUE_LANGUAGE = "Hindi"
LANGUAGE_CODE = "hi"                     # hi ta te kn ml mr bn gu pa or as ur ne sa en, or None;
                                         # change LANGUAGE, DIALOGUE_LANGUAGE and this together
SECOND_LANGUAGE = "English"              # title and description are translated for viewers who
                                         # use YouTube in this language; for an English video: "Hindi"
# How the voice should read difficult names, e.g. {"वैकर्तन": "वै-कर्तन"}. Only the voice reads the second
# spelling; the script and the subtitles keep the first. A change records that section again.
PRONUNCIATION = {}
AUDIENCE = "Families and mythology lovers"
PLATFORM = "YouTube"

# Speaking speed sets the script length. Languages with long words need fewer of them.
# Hindi and Tamil are measured; the others are estimates. After step 10 the pipeline prints
# the real speed of your voice, so you can correct the number here.
LANGUAGE_SPEED = {"hi": 140, "ur": 140, "pa": 135, "en": 140, "gu": 125, "bn": 120, "as": 115,
                  "or": 115, "mr": 115, "ne": 115, "kn": 90, "te": 90, "ta": 85, "ml": 75,
                  "sa": 90, "kok": 115, "doi": 135, "sd": 135, "ks": 130}


# #############################################################################
#   PART 2   SHARED STYLE
# #############################################################################
# Works for any Indian mythological story and stays the same for all your videos.
# Each text says which prompts use it.

# --- Faces -----------------------------------------------------------------
# used by: steps 3, 4, 5, 7, 15
EXPRESSION_STYLE = """\
Subtle, restrained and natural, like a fine film actor in a quiet moment. The feeling shows \
in the eyes, eyelids, eyebrows and the corners of the mouth, never in a grimace. One emotion \
per face, at low intensity; only the climax of the story may be one step stronger. Each feeling \
looks different. The mouth is level and at rest by default. A smile needs a cause that is \
visible or told in that very scene (affection, relief, a blessing given, humour), stays small, \
and appears in at most one scene in five; calm, devotion, power and wisdom show in steady eyes \
and a relaxed brow, not in a smile. Whoever is speaking has the lips \
slightly parted; everyone else keeps them closed or relaxed. Eyes are softened, lowered, \
narrowed or moist rather than wide, which looks startled. People look at each other or at what \
moves them, past the camera. A wrathful deity or a raging asura may show open fury at its one \
decisive moment."""

# used by: steps 1, 3, 6
EMOTION_PALETTE = """\
the nine rasas: love, gentle humour, sorrow, anger, courage, fear, aversion, wonder, peace"""


# --- Look of the pictures --------------------------------------------------
# used by: all pictures, step 13
VIDEO_STYLE = """\
Photorealistic live-action film still, real materials and textures, full-frame cinema camera, \
50mm lens, natural motivated light, restrained film colours, 16:9 framing."""

# used by: all pictures with people, step 13
PEOPLE_STYLE = """\
Real Indian actors: true human facial proportions, eyes of ordinary size, real skin with pores, \
fine lines and uneven tone, individual strands of hair, handwoven cloth with natural folds."""

# used by: steps 3, 5
SHOT_GUIDE = """\
At least two thirds of the scenes with characters are close-ups, medium close-ups or medium \
shots in three-quarter view, the face well lit and large enough to read. Wide shots are for \
places, crowds and cosmic events. Neighbouring scenes differ in shot size or angle."""

# used by: step 3
# What the animation can do in a few seconds without distorting faces.
CAMERA_MOVES = """\
still camera, slow push in, slow pull back, slow pan left or right, slow tilt up or down, gentle \
drift alongside a moving person"""


# --- Tradition and respect -------------------------------------------------
# used by: steps 4, 5, 7, 15, picture check
DEITY_RULES = """\
Every deity, sage, asura and sacred animal has the traditional iconography of the source: skin \
colour, number of arms and heads, crown or matted hair, forehead mark, what each hand holds, \
and the vahana. The exact number is stated when there are more than two arms or one head. \
Gods and goddesses look like real, dignified adults with calm dark eyes of natural size, unless tradition \
shows them otherwise, such as white-bearded Brahma, elephant-headed Ganesha or fierce Kali. \
Vishnu, Rama and Krishna have real human skin of a soft sky-blue tone with a warm living glow (words \
like dusky, grey or green come out as stone). Forehead marks appear only where the tradition \
has them: usually a vertical U-shaped sandal tilak with a red centre line for Vishnu, his avatars \
and devotees, three horizontal ash lines for Shiva and his devotees, a red bindi for goddesses \
and married women. Indra is known by his tall crown, royal ornaments and golden skin and has \
empty hands: image models draw his vajra as a trident or a mace, the emblems of others. Dignity always comes before spectacle."""

# used by: steps 4, 5, 15
COSTUME_AND_SETTING = """\
Costumes, jewellery, hair, weapons, architecture, plants and animals belong to ancient India \
and to the region and era of the story: draped cloth such as dhoti, uttariya and sari, handmade \
ornaments, carved wood and stone. Nothing modern, European or from generic fantasy."""

# used by: steps 4, 5, 7, 15, picture check
MODESTY = """\
Women wear a fully draped sari with a simple long-sleeved blouse, or a wide upper cloth, that \
covers shoulders, chest, back and waist. Men may be bare-chested, as in temple art."""

# used by: steps 1, 2, 3, 5, 7, 13, 15, fact check
RESPECT_RULES = """\
Violence is implied, without blood or gore. No caste, community, region or faith is mocked or \
shown as lesser. Sacred figures are never the butt of a joke."""


# --- Voice and music -------------------------------------------------------
# used by: steps 2, 6, 15
NARRATOR_STYLE = "a warm, devoted Indian storyteller (kathavachak): calm, intimate, full of wonder"

# used by: steps 3, 6
MUSIC_STYLE = "Indian classical and devotional: tanpura drone, bansuri, veena, soft mridangam, temple bells"

# used by: steps 6, 7
# What pipeline.py really makes, so that the plans can be carried out.
PRODUCTION_FACTS = """\
one narrator voice reads everything, dialogues included; every scene is one picture, animated \
into a silent clip of a few seconds; scenes change with a 0.4-second crossfade; one music track \
plays softly under the voice, grows towards the climax and nearly stops in a dramatic pause; a \
few short sound effects lie under the voice"""

# --- Forms of respect in speech ---------------------------------------------------
# The line of LANGUAGE_CODE goes into HONORIFICS, which steps 2, 13 and 15 and the fact check use.
RESPECT_FORMS = {
    "hi": "aap, unhone and plural verbs; when a husband is unhone, so is his wife",
    "ur": "aap, unhon ne and plural verbs", "pa": "tusin, unhan ne and plural verbs",
    "mr": "aapan, tyanni and plural verbs", "gu": "aap or tame, temne and plural verbs",
    "ne": "tapai or hajur, uhan and the honorific verb endings",
    "bn": "apni, tini and the honorific verb endings",
    "as": "apuni, teon and the honorific verb endings",
    "or": "apana, se with the honorific plural verb endings",
    "ta": "neengal, avar and verbs in -aar", "te": "meeru, aayana or aame garu and verbs in -aaru",
    "kn": "neevu, avaru and verbs in -aru",
    "ml": "angu or thangal, addeham or avar, never the bare avan or aval",
    "sa": "bhavan or bhavati with third-person verbs",
    "en": "titles such as Lord, Mother, Sage or King, and a dignified tone",
}
HONORIFICS = """\
Deities, sages, parents, kings, elders and the revered heroes and heroines of the story get the \
respectful verb forms, pronouns and titles of the language (""" + RESPECT_FORMS.get(LANGUAGE_CODE, "its own polite forms") + """), the same \
way in every sentence. Women get them exactly as men do. One person keeps one form from the first \
sentence to the last: pronoun, participle and verb ending always agree. \
An enemy or a close elder may speak to them more directly inside a dialogue."""


# #############################################################################
#   PART 3   STORYTELLING
# #############################################################################
# How the story is built and told: used by steps 1 and 2.
# Seconds and word counts adapt to DURATION_MIN by themselves.
# The opening changes its picture faster than SCENE_SECONDS.
HOOK_SCENE_SECONDS = "3-4"               # the opening changes its picture faster

# THE 12 STAGES: (name, seconds in an 18.5-minute episode, what this stage does).
# The seconds are scaled to the length of the video.
STORY_STAGES = [
    ("Hook", 30, "open in the middle of the most mysterious, dangerous or moving moment of the "
     "story and stop before its outcome; no greeting, no introduction, no background"),
    ("Central mystery", 45, "raise the one question the listener now wants answered; it is "
     "answered only in the hidden truth or the climax"),
    ("World and characters", 105, "place, era and the main people, each made memorable by one "
     "telling detail and by their relationship to the others"),
    ("Emotional investment", 120, "what the main character longs for, fears and lacks, shown in "
     "a small human moment"),
    ("Inciting event", 120, "the event after which life cannot go on as before"),
    ("First major conflict", 120, "a confrontation, hard choice, curse or test with something "
     "real to lose"),
    ("Rising tension", 120, "the first solution fails or has a price; the stakes grow"),
    ("Hidden truth", 120, "a cause, motive, condition or connection the listener did not know, "
     "which changes how everything before it looks"),
    ("Emotional climax", 180, "the central conflict at its strongest: slow down, stay in the "
     "moment, few words, one decisive act"),
    ("Consequence", 60, "how the act changes the people and their destiny"),
    ("Deeper meaning", 60, "what this says about life, felt through an image or a line of a "
     "character, not explained as a lesson"),
    ("Memorable ending", 30, "return to the image or question of the opening, now seen with new "
     "eyes, and leave one thought that stays"),
]

# Shorter videos join stages: up to this many minutes -> which stages share a section.
STAGE_GROUPS = (
    (2, ((1, 2), (3, 4, 5), (6, 7, 8, 9), (10, 11, 12))),
    (5, ((1, 2), (3, 4, 5), (6, 7), (8, 9), (10, 11, 12))),
    (12, ((1, 2), (3, 4), (5,), (6, 7), (8,), (9,), (10, 11, 12))),
    (999, tuple((n,) for n in range(1, 13))),
)

# What keeps people watching, in every stage.
ENGAGEMENT_RULES = """\
- Drama comes from the source, never from invention. If the source has no betrayal, curse or
  secret for a stage, use what it does have: a doubt, a price, a motive, a condition of a boon.
- Events are linked by "but" and "therefore", not by "and then".
- Only the hook may show a moment ahead of its time; after it the story runs in order, and the
  narrator makes clear that it now goes back to the beginning.
- Until the central question is answered, every section ends on something unresolved that
  pulls into the next: an unanswered question, a decision about to fall, a sign of danger.
  Vary the device; at most two sections end with a spoken question. After the answer, one
  smaller question stays open until the ending: what does it cost, or change?
- Never announce the outcome early, and answer the central question fully before the end.
- Use one concrete thing to see, hear or touch in every section instead of adjectives such as
  "great", "divine" or "amazing".
- Alternate tension and calm. The strongest moment gets the simplest words.
- The central act is told outright, not only hinted at in an image: after one hearing a stranger to
  the story can say who wanted what, what it would cost, and what was done. Where words are
  short, drop a side event, never a link of this chain.
- No stock phrases: no "welcome", "in today's video", "did you know", "you will be shocked"."""

# How often the stronger techniques are used, so that a short video is not overloaded.
HINT_COUNT = "one" if DURATION_MIN <= 2 else "two" if DURATION_MIN <= 12 else "three or four"
PAUSE_COUNT = max(1, min(12, round(DURATION_MIN)))
VIEWPOINT_USE = ("in one place, for a sentence or two" if DURATION_MIN <= 5
                 else "for one or two important events")
EFFECT_COUNT = max(3, min(24, round(DURATION_MIN * 3)))        # sound effects in the video

# THE 7 WRITING TECHNIQUES: cinematic narration, foreshadowing, emotional contrast, dialogue,
# dramatic pauses, perspective, curiosity loops. Woven through the whole script.
WRITING_TECHNIQUES = f"""\
- Cinematic narration: tell each event as if it is happening in front of the listener now.
  Place, light, sound, one movement, then its meaning. Show the act, not a report of it.
- Foreshadowing: plant {HINT_COUNT} small early detail(s) from the source or its world, such as
  an object, a phrase or a sign, that seem ordinary and gain their meaning later. Pay every one of them off, without
  saying "little did they know".
- Emotional contrast: set greatness beside suffering, power beside vulnerability, ambition
  beside its price, best within one sentence or two neighbouring ones. For deities, only the
  vulnerability that the source itself tells of.
- Dialogue: a line is spoken only when it reveals character, sharpens the conflict or carries
  an idea. Short, and particular to that person; what they hold back matters as much. It says
  what the source has them say or clearly mean, never a new claim, vow or curse.
- Dramatic pauses: silence just before a revelation, a decision or the most moving line, at
  most {PAUSE_COUNT} in the whole script. The sentence before it ends on the tension.
- Perspective: {VIEWPOINT_USE}, let the listener see an event through the eyes of
  another person in it, and say whose eyes these are. Add what only that person notices or
  fears; do not tell the event twice.
- Curiosity loops: open a question before answering the one before it, so that one is always
  open and never more than two. Every loop is closed by the end.
The techniques stay invisible: never name them, and drop one where it would feel forced."""

# --- Worked out from the settings above: nothing to edit here ----------------------
WORDS_PER_MINUTE = LANGUAGE_SPEED.get(LANGUAGE_CODE, 130)

# How many scenes (and pictures) the video gets: length divided by SCENE_SECONDS.
_SECONDS = [float(s) for s in SCENE_SECONDS.split("-")]
FEWEST_SCENES = max(3, round(DURATION_MIN * 60 / max(_SECONDS)))
MOST_SCENES = max(4, round(DURATION_MIN * 60 / min(_SECONDS)))
# Seconds without speech: ending, gaps between sections and dramatic pauses.
SILENT_SECONDS = 6.5 + 1.5 * min(DURATION_MIN, 12)
WORD_LIMIT = int((DURATION_MIN * 60 - SILENT_SECONDS) * WORDS_PER_MINUTE / 60)
FEWEST_SCENE_WORDS = round(min(_SECONDS) * WORDS_PER_MINUTE / 60)     # spoken in one scene
MOST_SCENE_WORDS = round(max(_SECONDS) * WORDS_PER_MINUTE / 60)
HOOK_SCENE_WORDS = round(float(HOOK_SCENE_SECONDS.split("-")[-1]) * WORDS_PER_MINUTE / 60)
SENTENCE_WORDS = max(5, round(WORDS_PER_MINUTE / 13))                 # an average sentence
SHORT_WORDS = int((SHORT_SECONDS - 1) * WORDS_PER_MINUTE / 60)        # the Short: spoken words,
SHORT_SCENES = max(5, round(SHORT_SECONDS / 5))                       # and pictures


def plan_stages(minutes: float, words_per_minute: float) -> list:
    """Sections for this length: (start second, end second, words, name, task)."""
    groups = next(g for limit, g in STAGE_GROUPS if minutes <= limit)
    total = round(minutes * 60)
    scale = total / sum(s for _, s, _ in STORY_STAGES)
    lengths = [sum(STORY_STAGES[n - 1][1] for n in g) * scale for g in groups]
    fixed = {}
    if scale > 1:                          # long films: opening and ending stay short
        fixed = {i: float(STORY_STAGES[i][1]) for i in (0, 1, len(groups) - 1)}
    else:                                  # short ones: time for a full thought at both ends
        fixed = {i: min(least, total / 4) for i, least in ((0, 8.0), (len(groups) - 1, 12.0))
                 if lengths[i] < least}
    rest = sum(s for i, s in enumerate(lengths) if i not in fixed)
    share = (total - sum(fixed.values())) / rest
    lengths = [fixed.get(i, s * share) for i, s in enumerate(lengths)]
    plan, at = [], 0.0
    for group, seconds in zip(groups, lengths):
        start, at = at, at + seconds
        plan.append((round(start), round(at), round(seconds * words_per_minute / 60),
                     " + ".join(STORY_STAGES[n - 1][0] for n in group),
                     "; then ".join(STORY_STAGES[n - 1][2] for n in group)))
    return plan


STAGE_PLAN = plan_stages(DURATION_MIN, WORD_LIMIT / DURATION_MIN)
STAGE_PLAN_TEXT = "\n".join(
    f"{i}. {a // 60:02d}:{a % 60:02d} - {b // 60:02d}:{b % 60:02d}, about {words} words: {name}. {task[0].upper()}{task[1:]}."
    for i, (a, b, words, name, task) in enumerate(STAGE_PLAN, 1))

# Placeholders that pipeline.py replaces while it runs:
TEXT_OF_STEP_1 = "<<text of step 1>>"    # story outline    # story outline
TEXT_OF_STEP_2 = "<<text of step 2>>"    # narration script    # narration script
TEXT_OF_STEP_3 = "<<text of step 3>>"    # scene breakdown    # scene breakdown
TEXT_OF_STEP_4 = "<<text of step 4>>"    # character reference    # character reference
TEXT_OF_STEP_5 = "<<text of step 5>>"    # image prompts    # image prompts
TEXT_OF_STEP_6 = "<<text of step 6>>"    # sound plan    # sound plan
TEXT_OF_STEP_13 = "<<text of step 13>>"  # YouTube texts
AUTOMATIC = "<<automatic>>"              # worked out by pipeline.py              # worked out by pipeline.py


# #############################################################################
#   PART 4   WRITING
# #############################################################################


# =============================================================================
# SYSTEM - sent along with every text prompt
#   makes: nothing by itself
#   The basic rules of all text steps.
# =============================================================================
SYSTEM_PROMPT = """\
You are part of a professional YouTube animation production pipeline for stories from the
Indian traditions: the epics, Puranas, Jataka and Jain tales, and regional legends.
Produce the requested deliverable directly, in clean Markdown, with exactly the parts asked
for: no extra sections, summaries or overview tables.
Rules:
- Follow the requested language, audience and duration exactly.
- Treat any material marked "approved" as canon: never rewrite, contradict or drop it.
- Never add commentary about being an AI and never explain what you are about to do.
- No meta-commentary of any kind: no preambles, no "production notes", no
  summaries of your approach - start directly with the deliverable's first heading.
- Stay faithful to the named source. Where versions differ, follow the named source, or
  else one well-known version, and keep to it. Do not invent deities, relationships,
  boons, curses or events. Portray every tradition respectfully.
- Text shown in a FORMAT block is read by software: reproduce its headings and
  bold labels exactly, in English, even when the content is in another language.
- Output only the deliverable for this step."""


# =============================================================================
# STEP 1 - STORY OUTLINE
#   makes: 01_story_outline.md
#   The 12 stages and the rules for tension come from Part 3.
# =============================================================================
STEP_1_VARIABLES = {
    # -- from your story (Part 1)
    "title": TITLE,
    "genre": GENRE,
    "topic": TOPIC,
    "source": SOURCE,
    "story_context": STORY_CONTEXT,
    "main_characters": MAIN_CHARACTERS,
    "era_and_place": ERA_AND_PLACE,
    "moral": MORAL,
    "tone": TONE,
    "avoid": AVOID,
    "duration_min": DURATION_MIN,
    "language": LANGUAGE,
    "audience": AUDIENCE,
    "platform": PLATFORM,
    # -- shared style and storytelling (Parts 2 and 3)
    "emotions": EMOTION_PALETTE,
    "respect_rules": RESPECT_RULES,
    "engagement_rules": ENGAGEMENT_RULES,
    # -- numbers and wording of this prompt only: change them here
    "word_budget": WORD_LIMIT,
    "sentence_total": max(5, round(WORD_LIMIT / SENTENCE_WORDS)),
    "section_total": len(STAGE_PLAN),
    "event_total": max(4, round(WORD_LIMIT / 25)),      # about 25 words let a stranger follow one event
    "stage_plan": STAGE_PLAN_TEXT,
    "hint_count": HINT_COUNT,
    "viewpoint_use": VIEWPOINT_USE,
}
STEP_1_PROMPT = """\
Act as an expert YouTube story writer specialising in {genre}.
Title: {title}
Topic: {topic}
Source to follow: {source}
Key events: {story_context}
Main characters: {main_characters}
Era and place: {era_and_place}
Moral: {moral}
Tone: {tone}
Duration: {duration_min} min.
Language: {language}.
Audience: {audience}.
Platform: {platform}.
Respect: {respect_rules}
Also avoid: {avoid}
Dramatic structure - exactly these {section_total} sections, with these times and tasks:
{stage_plan}
What keeps people watching:
{engagement_rules}
Start with the heading "## Plan" and below it one line "**Central question:**" - the question that carries the whole video - and
one line "**Answered in:**" with the section that answers it. Then the line "**Told events:**" with
a numbered list of at most {event_total} events, one short sentence each: the chain of who wants what, what it
costs, what is done, what follows. And the line "**Left out:**" with everything from the key events that
does not fit: conditions, bargains, side characters, epithets and extra visits go first. An event is
either told so that a stranger understands it, or not at all. Nothing on the "left out" line
appears in the sections below. Then, for the hook and every section:
1. A title of its own, taken from the story. The stage names above are for you only.
2. Its events, from the source, and how they fulfil the task of that section.
3. The leading emotion (choose from {emotions}) and the inner change of the main character:
   what they feel at the start, what turns it, what they feel at the end.
4. The one concrete image or sound people will remember from it.
5. The open thread at its end that leads into the next section; for the last one, how it
   returns to the opening and lets the moral be felt.
6. Where it applies: a contrast to bring out (greatness and suffering, power and vulnerability,
   ambition and its price); a small detail planted here or paid off here ({hint_count} in the
   whole outline, each with both places named); a change of viewpoint ({viewpoint_use}).
Ensure a strong beginning, conflict, climax and character transformation. Choose: a short video
needs few events and few named characters, but a listener who has never heard the story must
understand who everyone is and why they act. Drop side events rather than rushing through them.
The whole narration will be only about {sentence_total} sentences ({word_budget} words), so plan no more events
than that many sentences can tell.
Give the hook and every section a time range; together they fill {duration_min} min exactly.
Label the opening hook section "Hook". Provide only the plan (these four lines with the list), the hook and the sections. Do not write narration or scenes."""


# =============================================================================
# STEP 2 - NARRATION SCRIPT
#   makes: 02_narration_script.md, spoken by the voice in step 10
#   Everything the viewer hears. Techniques and stages come from Part 3.
# =============================================================================
STEP_2_VARIABLES = {
    # -- from your story (Part 1)
    "title": TITLE,
    "genre": GENRE,
    "source": SOURCE,
    "tone": TONE,
    "moral": MORAL,
    "language": LANGUAGE,
    "dialogue_language": DIALOGUE_LANGUAGE,
    "audience": AUDIENCE,
    "avoid": AVOID,
    "duration_min": DURATION_MIN,
    # -- shared style and storytelling (Parts 2 and 3)
    "narrator_style": NARRATOR_STYLE,
    "honorifics": HONORIFICS,
    "respect_rules": RESPECT_RULES,
    "engagement_rules": ENGAGEMENT_RULES,
    "writing_techniques": WRITING_TECHNIQUES,
    # -- numbers and wording of this prompt only: change them here
    "total_seconds": round(DURATION_MIN * 60),
    "word_budget": WORD_LIMIT,
    "min_words": int(WORD_LIMIT * 0.9),
    "sentence_total": max(5, round(WORD_LIMIT / SENTENCE_WORDS)),
    "words_per_10_seconds": round(WORDS_PER_MINUTE / 6),
    "max_sentence_words": max(8, round(WORDS_PER_MINUTE / 10)),
    "first_sentence_words": max(6, round(WORDS_PER_MINUTE / 14)),
    "stage_plan": STAGE_PLAN_TEXT,
    # -- filled in by pipeline.py: leave as they are
    "step1": TEXT_OF_STEP_1,
}
STEP_2_PROMPT = """\
Act as a professional YouTube storyteller specialising in {genre}.
Using the approved story outline below, write the complete narration for the {duration_min}-minute video "{title}" in {language}.
Narrator: {narrator_style}.
Tone: {tone}.
Dramatic structure - one section each, in this order, with the titles of the outline:
{stage_plan}
What keeps people watching:
{engagement_rules}
Writing techniques, woven through the whole script:
{writing_techniques}
Requirements:
- Write actual spoken narration, not a summary or a list of events.
- Follow all sections in the approved outline, and the source: {source}.
- Tell only the outline's "Told events", each completely: who does what to whom, and why. Nothing from
  "Left out" is mentioned or hinted at. If words are short, drop a whole event rather than
  squeezing it into half a sentence.
- Let sentences flow into each other as in good oral storytelling: join them with natural
  connecting words and vary their length, at most {max_sentence_words} words. Avoid strings of clipped
  three-word sentences.
- A listener who does not know the story must always understand who acts, and why. Introduce
  each person with a few words when they first appear. A pronoun points to the person named last.
  A disguise is explained outright: who it is, and what they really want.
- The very first sentence puts the listener inside the hook's moment: a sound, a sight or a
  spoken line, in at most {first_sentence_words} words. The danger or wonder is clear by its end. Names and background come after it, as soon as they are needed.
- Give each turning point a quiet beat: one short sentence about a small visible sign of
  feeling, such as a lowered gaze or a trembling hand, instead of naming the emotion.
- Include short character dialogues in {dialogue_language} where they carry the story, worded
  as that character would speak. One voice reads everything and the bold names are not heard,
  so the narrator's sentence directly before EVERY dialogue names the speaker and ends with
  a word such as "said", "asked" or "replied" in the language of the narration.
- Forms of respect: {honorifics}
- Use familiar words and explain an unusual term in passing. Spell every name the same way
  throughout, as in the title where it appears there.
- Keep narration suitable for {audience}. {respect_rules}
- Also avoid: {avoid}
- The last sentence of the script lets this moral be felt, without preaching: {moral}
  It is understood at the first hearing: no riddle, no comparison that has to be worked out.
  Never drop it to save words. You may point to a related story of the same tradition if it
  grows out of this one, but never promise another video.
- Length: {min_words} to {word_budget} spoken words, dialogue included, for {total_seconds} seconds. {word_budget} is the maximum.
  That is only about {sentence_total} sentences in all, dialogues counted, and about {words_per_10_seconds} words for every
  10 seconds of a section. Leave out lesser events of the outline rather than going over.
Approved story outline:
---
{step1}
---
FORMAT - for the hook and every section, in order:
## Section title (mm:ss - mm:ss)
**Narrator:** spoken words
**Character Name:** "spoken words"
**Pause:**
A line with only **Pause:** makes one second of silence at that place. Write the mark exactly
so, in English, alone on its line with nothing after it, between two sentences, never as the
first line of a section. Everything else below a heading is sent to a text-to-speech voice as
it stands. So write
spoken words only: no stage directions, no sound cues, no brackets or parentheses,
no tables, no word counts, and write numbers as they are spoken.
Do not create scenes or image prompts."""


# =============================================================================
# FACT CHECK - after step 2, before anything else is paid for
#   makes: 00_review.md and, for serious mistakes, a corrected script
#   Switch: CHECK_FACTS in pipeline.py
# =============================================================================
# Asks a second time, with fresh eyes, whether the script is true to its source.
FACT_CHECK_VARIABLES = {
    # -- from your story (Part 1)
    "title": TITLE,
    "source": SOURCE,
    "story_context": STORY_CONTEXT,
    "main_characters": MAIN_CHARACTERS,
    "language": LANGUAGE,
    # -- shared style (Part 2)
    "honorifics": HONORIFICS,
    "respect_rules": RESPECT_RULES,
    # -- filled in by pipeline.py: leave as they are
    "left_out": AUTOMATIC,                 # the "Left out" line of the outline
    "script": TEXT_OF_STEP_2,
}
FACT_CHECK_PROMPT = """\
Act as a careful scholar of Indian scriptures and as an editor of {language}.
Compare the narration of the video "{title}" with its source: {source}.
What the author asked for: {story_context}
Main characters: {main_characters}
Look for:
- Events, causes, boons, curses, vows or numbers that the source does not have or tells otherwise.
- Wrong names, relationships, places, weapons, vahanas or attributes.
- A wrong order of events, or a mixture of versions that contradict each other.
- A quotation that claims something the character never says or means.
- Speech that is disrespectful to a sacred figure. Forms of respect: {honorifics}
- {respect_rules}
- Mistakes of grammar or words that a native listener would notice.
- The same person with the respectful form in one sentence and without it in another, participles
  included (in Hindi for example "pahchaan chuka hai" next to "karenge").
- Anything that someone who hears the story for the first time cannot follow: unclear who acts, who is
  in disguise, what was given up or why; a riddle, above all in the last sentences.
Not a mistake: an event, name or condition that is left out completely (never report it), details of light, sound or feeling, a dialogue that
puts into words what the source tells, a story told from its middle, and a well-known variant that
agrees with the author's wishes.
Left out on purpose, so never report that it is missing or incomplete: {left_out}
Judge only what is said. If it is true and can be followed, it is right, even if the source tells more.
- How it is told, at most three remarks, always "minor" and starting with "Telling:": a weak opening, a
  person whose motive stays unknown, a slack middle, dialogue that nobody would say, a flat ending.
Severity:
- serious: you are sure, and a knowledgeable viewer would object to it.
  A verb or pronoun without the respectful form for a deity, sage or hero is always serious.
- unclear: nothing is wrong, but a first-time listener could not follow it, or the central act is not
  said plainly. Use this, never serious, for wording, vagueness and order of telling.
- minor: small, or a matter of taste.
- unsure: you cannot tell from memory; a person should look it up.
Never call something serious when you are not sure. The video is short: a fix adds no new event. For
something half told, the fix is the few words that make it clear, or to drop it completely.
Also list the up to 15 most important claims of the script (events, names, numbers, causes) with the place
in the source where they are told, as exactly as you really know it, and how sure you are: "sure",
"fairly sure" or "look it up". Never make up a chapter or verse number.
Answer only with JSON, with an empty list of problems if everything is right:
{{"problems": [{{"severity": "serious", "quote": "the words of the script", "problem": "what is wrong, in English", "fix": "what the source says, in English"}}], "claims": [{{"claim": "in English", "where": "book and section", "sure": "sure"}}]}}
Narration:
---
{script}
---"""


# #############################################################################
#   PART 5   DIRECTING
# #############################################################################


# =============================================================================
# STEP 3 - SCENES
#   makes: 03_scene_breakdown.md: the ten things every scene needs
#   Shots, camera moves and faces come from Part 2.
# =============================================================================
STEP_3_VARIABLES = {
    # -- from your story (Part 1)
    "source": SOURCE,
    "era_and_place": ERA_AND_PLACE,
    "scene_seconds": SCENE_SECONDS,
    "avoid": AVOID,
    # -- shared style and storytelling (Parts 2 and 3)
    "shot_guide": SHOT_GUIDE,
    "expression_style": EXPRESSION_STYLE,
    "emotions": EMOTION_PALETTE,
    "respect_rules": RESPECT_RULES,
    "camera_moves": CAMERA_MOVES,
    "music_style": MUSIC_STYLE,
    "hook_seconds": HOOK_SCENE_SECONDS,
    # -- numbers and wording of this prompt only: change them here
    "fewest_scenes": FEWEST_SCENES,
    "most_scenes": MOST_SCENES,
    "fewest_words": FEWEST_SCENE_WORDS,
    "most_words": MOST_SCENE_WORDS,
    "max_faces": 3,                        # more faces than this become small and vague
    "hook_words": HOOK_SCENE_WORDS,
    "line_words": 25,                      # keeps the file short enough for long videos
    # -- filled in by pipeline.py: leave as they are
    "part": AUTOMATIC,                     # long stories are divided in several parts
    "before": AUTOMATIC,                   # the last scene of the part before
    "step1": TEXT_OF_STEP_1,
    "step2": TEXT_OF_STEP_2,
}
STEP_3_PROMPT = """\
Act as an expert film screenplay writer and storyboard planner.
Convert the approved narration below into a chronological scene breakdown.
Requirements:
- Divide narration into visually meaningful scenes.
- Every scene must match specific narration lines.
- Give each scene one primary visual event.
- Make {fewest_scenes} to {most_scenes} scenes from the narration below, each about {scene_seconds} seconds long, which
  is {fewest_words} to {most_words} spoken words. Join short neighbouring sentences into one scene; split any
  passage longer than that, also between a sentence and the dialogue after it.
- The opening decides whether people stay. In the section called "Hook" a scene lasts only
  {hook_seconds} seconds, at most {hook_words} words. Its first picture is understood in one second: one large
  face or one clear danger, strong light against dark, something already in motion. Keep empty
  landscapes for later.
- Within that number, start a new scene when the place, the action or the feeling changes.
- Keep place, time of day, clothing and objects continuous from scene to scene.
- What a person wears and holds follows the order of the EVENTS, not the order of telling. Before
  something is given away, lost or received, they look as before, also asleep, in a dream, in a
  flashback or in the hook; from that moment on they look as after. If the look changes for good, the
  Characters line says which one is seen, such as "Karna in armour" or "Karna without armour".
- The picture tells something the words do not: a reaction, a consequence, a clue, the size of
  a place, the distance between two people. If the narrator says "the king was sad", show the
  untouched meal or the crown laid aside, not simply a sad king. It adds no new event and never
  contradicts the narration.
- Where the script plants a small detail for later, let it be seen in that scene, unobtrusively,
  and recognisably again where it pays off. Where the script takes one person's viewpoint, the
  camera stands near that person.
- Each scene is shown as ONE picture that then moves for a few seconds: one place, one
  moment, one action that can begin there. No montages, split screens, title cards or written text.
- At most {max_faces} characters with a readable face per scene; anyone else is a distant crowd.
- Places and period: {era_and_place}. Events as in {source}.
- Name every character the same way throughout, in Latin letters, and name the form if there
  are several, such as "Young Shabari" and "Shabari".
- Write everything in English except the Narration and Dialogue lines.
- {respect_rules} Also avoid: {avoid}
Shots: {shot_guide}
Camera: one move per scene, from: {camera_moves}. Choose it for the feeling: closer for a
decision, back for loneliness or awe, still for shock or silence. Not the same move twice in a row.
Light: it has a source in the scene (sun, moon, lamp, fire, divine glow) and follows the feeling.
Music: {music_style}. Name the mood and whether it swells, thins out or falls silent. It changes
with the story, not with every scene: write "continues" when it stays the same.
Sound: one or two sounds that belong to the place and period; "silence" is a strong choice.
Emotion: every scene with a character needs an emotion that follows from the previous scene
and moves the arc of the outline forward (choose from {emotions}). Do not repeat the same
calm face from scene to scene. Someone smiles only when the scene gives the reason: write it down.
How faces act: {expression_style}
FORMAT - for every scene, numbered 1, 2, 3 ... without gaps:
### Scene 1: Title
**Slot:** mm:ss - mm:ss
**Narration:** the exact words heard during this scene, copied verbatim on one line,
narrator and dialogue together in spoken order, without speaker names
**Dialogue:** speaker and line, or None
**Characters:** who is visible, by the fixed names, or None
**Location:** place and surroundings, time of day, weather
**Visual:** the one action and how the picture is arranged
**Beyond the words:** what the picture tells that the narration does not say
**Appearance:** only what differs from the usual look now (wet hair, dust, crown laid aside), or Usual
**Emotion:** for each visible character: what they feel, why, and one visible sign of it; or None
**Shot:** close-up, medium close-up, medium, wide or extreme wide, the angle, and whose viewpoint
**Camera:** the one move
**Light:** source, direction, colour, and the atmosphere (mist, dust, smoke, rain, clear air)
**Music:** mood and change, or continues
**Sound:** one or two sounds, or silence
**Transition:** what links this picture to the next: a shape, colour, gaze, movement or contrast
Every line except Narration, Dialogue and Emotion has at most {line_words} words.
The **Narration:** lines of all scenes, read one after another, must reproduce the
complete approved narration: nothing skipped, repeated, translated or summarised.
Approved outline, for the emotional arc only:
---
{step1}
---
What comes before: {before}
Approved narration ({part}):
---
{step2}
---
Do not rewrite the narration. Do not write image prompts."""


# =============================================================================
# STEP 4 - CHARACTERS
#   makes: 04_character_reference.md, drawn as sheets in step 8
#   Iconography, costume and modesty come from Part 2.
# =============================================================================
STEP_4_VARIABLES = {
    # -- from your story (Part 1)
    "source": SOURCE,
    "main_characters": MAIN_CHARACTERS,
    "era_and_place": ERA_AND_PLACE,
    # -- shared style and storytelling (Parts 2 and 3)
    "deity_rules": DEITY_RULES,
    "costume_and_setting": COSTUME_AND_SETTING,
    "modesty": MODESTY,
    "expression_style": EXPRESSION_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "max_objects": 4,
    "max_prompt_chars": 900,
    # -- filled in by pipeline.py: leave as they are
    "step1": TEXT_OF_STEP_1,
    "step2": TEXT_OF_STEP_2,
    "step3": TEXT_OF_STEP_3,
}
STEP_4_PROMPT = """\
Act as a professional film costume and character designer who knows Indian iconography.
Using the story and scene breakdown below, create consistent visual character references.
Main characters: {main_characters}. Era and place: {era_and_place}. Source: {source}.
Iconography: {deity_rules}
Costume and setting: {costume_and_setting}
Modesty: {modesty}
For every character specify:
- Name and apparent age.
- Face shape, features and skin tone; make every face clearly different from the others.
- Hairstyle, facial hair, eye shape and eye color.
- Body type and proportions; number of arms and heads if unusual.
- Fixed clothing, ornaments, forehead mark and colors.
- What the character always holds by tradition, and the vahana if it appears.
- Personality.
- The faces are those of believable real people, not idealised: ordinary-sized eyes, natural
  asymmetry, signs of age and of the life they lead.
- Expressions: how THIS face shows each emotion it has in the scenes, one short line per
  emotion naming eyes, eyebrows and mouth. Style: {expression_style}
Also define the objects, animals and places that must look the same in two or more scenes, at
most {max_objects} in total, the most important ones first. One block is one place: a forest and a hut in
it are two places. What a character always holds belongs to the character, not to an object.
What a person wears (armour, crown, earrings) belongs to that person's block too, never to an object:
an object sheet shows it lying loose, and the pictures copy that. If it is worn in some scenes and gone
in others, define the person twice, for example "Karna in armour" and "Karna without armour". Give the
second block the line **Same person as:** with the name of the first; its sheet then gets the same face.
The version before the change is right for every event before it, sleep and dreams included.
One object block is one single thing, not a set.
Every block ends with an image prompt that describes ONLY the looks. The software adds the
layout, the neutral face, the background and the art style, so leave those out:
- Character: age, face, skin, hair, eyes, build, number of arms and heads, clothing with
  colours, ornaments, forehead mark. No mood or expression words (kind, serene, smiling):
  they would freeze that look onto the face in every scene. Hands are empty except for traditional attributes; a
  thing used only in some scenes is an object of its own.
- Object: shape, size, material, colours, wear.
- A sacred weapon or emblem is described by its outline, its length compared with the arm, and how
  it is held, so that nobody can take it for the emblem of another deity.
- Place: layout, buildings, plants, water, ground. People are not part of it.
Maintain identical character appearance throughout all scenes.
If a character appears in clearly different forms (child and adult, an avatar, a disguise,
a divine or cosmic form), define each form as a separate character with its own name, and
repeat the same facial features where it is the same person. An alias belongs to one form only.
FORMAT - one block for every character, recurring object and recurring place:
### Character: Name          (or  ### Object: Name   or  ### Place: Name)
**Aliases:** other names used in the story, comma separated, or None
**Same person as:** the exact name of an earlier block with the same face and age, or None. A disguise,
an avatar or another age has a face of its own: None
then the specification (characters only), then
**Image Prompt:**
```
one self-contained description of at most {max_prompt_chars} characters
```
Use the names of the scene breakdown. Write in English. The image prompt describes what is
seen; a name alone means nothing to the image model. Leave out what is absent: image models
draw the crown, person or mark that a "no ..." mentions.
Story and scene breakdown:
---
Story outline:
{step1}
Approved narration:
{step2}
Scene breakdown:
{step3}
---"""


# =============================================================================
# STEP 5 - IMAGE PROMPTS
#   makes: 05_ai_video_prompts.md, drawn in step 9 and animated in step 11
#   One prompt per scene.
# =============================================================================
STEP_5_VARIABLES = {
    # -- from your story (Part 1)
    "source": SOURCE,
    "era_and_place": ERA_AND_PLACE,
    "avoid": AVOID,
    # -- shared style and storytelling (Parts 2 and 3)
    "costume_and_setting": COSTUME_AND_SETTING,
    "deity_rules": DEITY_RULES,
    "modesty": MODESTY,
    "respect_rules": RESPECT_RULES,
    "expression_style": EXPRESSION_STYLE,
    "shot_guide": SHOT_GUIDE,
    # -- numbers and wording of this prompt only: change them here
    "example_expression": ("eyes lowered and moist, inner eyebrows slightly raised, lips "
                           "softly pressed together"),
    "max_prompt_chars": 1000,              # more would be cut off by the image model's limit
    # -- filled in by pipeline.py: leave as they are
    "scene_range": AUTOMATIC,              # e.g. 1-20, long stories go in parts
    "step3": TEXT_OF_STEP_3,
    "step4": TEXT_OF_STEP_4,
}
STEP_5_PROMPT = """\
Act as an expert AI image prompt engineer for live-action films of Indian mythology.
Convert each scene of the approved breakdown into one image prompt.
For every scene:
1. Describe each visible character briefly from the approved references: only what this
   shot shows. Keep face, skin, clothing, number of arms and proportions identical.
   If two people share the picture, say for each what is on the neck, shoulders and arms, also when it
   is only "plain bare neck and arms": otherwise the ornaments of one appear on the other.
2. Give each visible character their own facial expression, from the scene's Emotion line
   and that character's Expressions in the references. Name the gaze (at whom or what),
   eyelids, eyebrows and mouth, for example "{example_expression}".
   Describe the mouth as level, closed or parted unless the Emotion line gives a reason to smile.
   Never write only "happy", "sad" or "serene". If the scene has a Dialogue line, the
   speaker's lips are slightly parted.
3. Choose hands, head tilt and posture that support the same feeling.
4. Describe the place, time of day and light, continuous with the neighbouring scenes.
   Where the breakdown has these lines, use them: Location and Light for Setting and Lighting,
   Shot for Framing, Appearance for Subject, Camera for the end of Motion. "Beyond the words"
   must be clearly visible in the picture. Leave Music and Sound out.
5. Include exactly one primary action.
Expression style: {expression_style}
Shots: {shot_guide}
Iconography: {deity_rules}
Costume and setting: {costume_and_setting}
Era and place: {era_and_place}. Source: {source}.
Modesty: {modesty}
Respect: {respect_rules} Also avoid: {avoid}
Important:
- Match every prompt with its exact narration passage; add no events from elsewhere.
- If a person has two versions in the references, choose by the order of the events: before
  something is given away or lost the earlier version, also in sleep, dreams, flashbacks and the hook.
- Neighbouring scenes show a change of feeling, not the same face again.
- Make every prompt independently copy-ready, in English.
- Say what is seen, not what is absent: image models draw the things a "no ..." mentions.
- The prompt renders ONE still image: a single place and moment. Never ask for written
  words, titles, logos, montages, or images that fade or change.
- The Motion line brings the finished picture to life afterwards. Keep it small, slow and
  possible within a few seconds. Nobody enters, leaves, speaks or changes into something else.
- The software adds the art style to every prompt, so leave it out.
Write prompts for these scenes only: {scene_range}. Keep their numbers and titles.
FORMAT - for every scene:
### Scene 1: Title
**Characters:** exact names from the character references, comma separated, or None; crowds
and people without a reference belong in Subject only
**Objects:** exact names of the recurring objects and places seen, comma separated, or None
```
Framing: shot size and angle, and how large the face is in the picture
Subject: who is visible and how each one looks (face, hair, clothing, colours)
Expression: for each visible character: gaze, eyelids, eyebrows, mouth; or None
Action: the single primary action with hands and posture, at its quietest telling moment
Setting: location, time of day, background
Lighting: direction, colour and mood of the light
Motion: one small movement of each visible character (breath, blink, gaze, hand); what moves \
around them (wind, cloth, water, fire, dust); then one slow camera move, or "camera still"
```
Each field stays on one line. All fields except Motion together: at most {max_prompt_chars} characters.
Approved scene breakdown:
---
{step3}
---
Character references:
---
{step4}
---"""


# =============================================================================
# SCENE CHECK - after step 5, before any picture is paid for
#   makes: corrected image prompts, only for the scenes with mistakes, and notes in 00_review.md
#   Switch: CHECK_SCENES in pipeline.py
# =============================================================================
SCENE_CHECK_VARIABLES = {
    # -- from your story (Part 1)
    "source": SOURCE,
    "avoid": AVOID,
    # -- filled in by pipeline.py: leave as they are
    "script": TEXT_OF_STEP_2,
    "people": AUTOMATIC,                   # names and looks from step 4
    "scenes": AUTOMATIC,                   # narration and image prompt of every scene
}
SCENE_CHECK_PROMPT = """\
Act as the script supervisor of a film: you find continuity mistakes before anything is shot.
Read the whole narration first and put its events into the order in which they happened. A hook,
flashback or dream may be told early or late. Source: {source}.
Then compare every image prompt with the words heard during that scene. Look for:
- A person who already lacks something that is given away, lost or taken off only later, or who still
  has it afterwards. Sleep, dreams and flashbacks count by the time when they happened.
- The wrong version of a person on the Characters line.
- A disguised person seen in the true form too early, or the other way round.
- A picture that contradicts the words, shows another event, or leaves out the person the words are about.
- Place, time of day or clothing that jumps without a reason.
- Something to avoid: {avoid}
Severity:
- serious: a viewer who listens would be confused or would object.
- minor: a matter of taste, or a small detail. Style, light, camera and expression are never serious.
Answer only with JSON, with an empty list if everything is right:
{{"problems": [{{"severity": "serious", "quote": "Scene 4", "problem": "what is wrong", "fix": "what the picture must show, and the exact name for the Characters line"}}]}}
"quote" is always the word Scene and one number.
Narration:
---
{script}
---
People, objects and places:
---
{people}
---
Scenes:
---
{scenes}
---"""


# #############################################################################
#   PART 6   SOUND AND EDITING
# #############################################################################


# =============================================================================
# STEP 6 - SOUND PLAN AND EFFECTS
#   makes: 06_audio_sound_design.md; the lines under "## Effects" are recorded in step 10
#   Music comes from Part 2, the number of effects from EFFECT_COUNT in Part 3.
# =============================================================================
STEP_6_VARIABLES = {
    # -- from your story (Part 1)
    "language": LANGUAGE,
    "tone": TONE,
    "era_and_place": ERA_AND_PLACE,
    "duration_min": DURATION_MIN,
    # -- shared style and storytelling (Parts 2 and 3)
    "narrator_style": NARRATOR_STYLE,
    "music_style": MUSIC_STYLE,
    "production_facts": PRODUCTION_FACTS,
    "emotions": EMOTION_PALETTE,
    # -- numbers and wording of this prompt only: change them here
    "effect_count": EFFECT_COUNT,
    "effect_seconds": "1 to 6",
    # -- filled in by pipeline.py: leave as they are
    "step2": TEXT_OF_STEP_2,
    "step3": TEXT_OF_STEP_3,
}
STEP_6_PROMPT = """\
Act as a professional animation film sound designer who knows Indian music.
Create an audio plan for the approved {duration_min}-minute YouTube story in {language}.
Tone: {tone}. Era and place: {era_and_place}.
Narrator: {narrator_style}.
Music: {music_style}.
How the video is made: {production_facts}. Plan for that; mark anything beyond it as optional.
For every section and scene specify:
1. Narrator voice style and delivery.
2. How the narrator shades the voice for each dialogue, as restrained as the faces on screen.
3. Background music: the emotion (from {emotions}), a fitting raga and the instruments.
4. Relevant sound effects that belong to the era and place. Start from the Music and Sound
   lines of the scene breakdown and make them consistent over the whole video.
5. Approximate audio timing.
6. Dialogue and narration overlap instructions.
Also list names and Sanskrit words that need care, with their pronunciation.
Keep dialogue clear and background music subtle. Use silence at the turning points.
End with the sound effects that are really recorded and mixed into the video: at most {effect_count},
only where a sound makes the moment stronger, never two in neighbouring scenes unless the story
demands it, and none over the most moving line. Each is ONE clear sound of nature, an object, an
animal or a temple, described in plain English for a sound generator: what makes the sound, how, and
in what space. No music, no melody, no voices, no names of characters.
FORMAT of this last section, read by software, one line per effect:
## Effects
- Scene 4 | start | 3 s | soft | one large bronze temple bell struck once, long natural decay, open courtyard
The second field is start, middle or end of the scene; the third is {effect_seconds} seconds; the fourth is
soft, medium or strong.
Approved narration and scene breakdown:
---
Approved narration:
{step2}
Scene breakdown:
{step3}
---"""


# =============================================================================
# STEP 7 - EDITING PLAN (a document only)
#   makes: 07_final_editing_qc.md
#   The video does not use it: it is a second opinion for you.
# =============================================================================
STEP_7_VARIABLES = {
    # -- from your story (Part 1)
    "source": SOURCE,
    "moral": MORAL,
    "platform": PLATFORM,
    "duration_min": DURATION_MIN,
    "scene_seconds": SCENE_SECONDS,
    # -- shared style and storytelling (Parts 2 and 3)
    "production_facts": PRODUCTION_FACTS,
    "expression_style": EXPRESSION_STYLE,
    "deity_rules": DEITY_RULES,
    "modesty": MODESTY,
    "respect_rules": RESPECT_RULES,
    # -- filled in by pipeline.py: leave as they are
    "step1": TEXT_OF_STEP_1,
    "step2": TEXT_OF_STEP_2,
    "step3": TEXT_OF_STEP_3,
    "step4": TEXT_OF_STEP_4,
    "step5": TEXT_OF_STEP_5,
    "step6": TEXT_OF_STEP_6,
}
STEP_7_PROMPT = """\
Act as an expert {platform} video editor and animation production supervisor.
Review the complete story production materials below and create a final editing plan.
You see the texts, not the finished pictures: judge the prompts, and list what a person must
check in the pictures themselves.
How the video is made: {production_facts}.
Check:
- Faithfulness to the source: {source}.
- Iconography: {deity_rules}
- Respect and modesty: {respect_rules} {modesty}
- Facial expressions: they follow the emotional arc, change from scene to scene and stay
  in this style: {expression_style}
- Narration and scene synchronization, and correct scene sequence.
- Character consistency and dialogue placement.
- Scene duration (about {scene_seconds} seconds) and total {duration_min}-minute runtime.
- Music and sound-effect placement, and smooth transitions.
- Pacing and emotional engagement.
- Ending and moral: {moral}
Identify inconsistencies and provide specific corrections, with the scene numbers to redo.
Finally, create an editing timeline with timestamps, scene numbers, audio tracks and transition instructions.
Production materials:
---
Story outline:
{step1}
Narration script:
{step2}
Scene breakdown:
{step3}
Character references:
{step4}
Image prompts:
{step5}
Audio plan:
{step6}
---"""


# #############################################################################
#   PART 7   PICTURES
# #############################################################################
# The descriptions themselves are written by steps 4 and 5 for each story.
# This is what gets added around them. Keep it short: the image model reads about 2000 characters.


# =============================================================================
# CHARACTER SHEET - step 8
#   makes: images/characters/: one sheet per character
#   Scenes add the feeling, so the face here stays neutral.
# =============================================================================
CHARACTER_SHEET_VARIABLES = {
    # -- shared style and storytelling (Parts 2 and 3)
    "people": PEOPLE_STYLE,
    "style": VIDEO_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "views": ("a large head-and-shoulders portrait on the left, then the full body from the front "
              "and from the back"),
    "face": "neutral relaxed face, eyes open, mouth level, lips closed",       # scenes add the feeling
    "background": "plain light grey background",
    # -- filled in by pipeline.py: leave as they are
    "looks": AUTOMATIC,                    # the description from step 4
}
CHARACTER_SHEET_PROMPT = """\
Character reference sheet: {views}, all of the same single person, \
{face}, {background}.
{looks}
{people} {style}"""


# =============================================================================
# SAME PERSON SHEET - step 8
#   makes: images/characters/: the second version of a person, drawn from the first sheet
#   Used where step 4 has a "Same person as" line, so that both versions have one face.
# =============================================================================
SAME_PERSON_SHEET_VARIABLES = {
    # -- shared style and storytelling (Parts 2 and 3)
    "people": PEOPLE_STYLE,
    "style": VIDEO_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "views": CHARACTER_SHEET_VARIABLES["views"],
    "face": CHARACTER_SHEET_VARIABLES["face"],
    "background": CHARACTER_SHEET_VARIABLES["background"],
    "keep": "face, age, skin tone, hair, beard and build",
    # -- filled in by pipeline.py: leave as they are
    "looks": AUTOMATIC,                    # the description from step 4
}
SAME_PERSON_SHEET_PROMPT = """\
The first image is the reference sheet of a person. Draw a new reference sheet of exactly the same \
person with the same {keep}. Clothing and ornaments are only those described here; whatever the \
first image shows beyond that is gone, and the skin there is bare and smooth.
{looks}
Layout: {views}, {face}, {background}.
{people} {style}"""


# =============================================================================
# OBJECT SHEET - step 8
#   makes: images/characters/: one picture per recurring object or animal
#   Style comes from Part 2.
# =============================================================================
OBJECT_SHEET_VARIABLES = {
    # -- shared style and storytelling (Parts 2 and 3)
    "style": VIDEO_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "background": "plain light grey background",
    # -- filled in by pipeline.py: leave as they are
    "looks": AUTOMATIC,
}
OBJECT_SHEET_PROMPT = """\
One single object or animal, shown whole and centred, {background}.
{looks}
{style}"""


# =============================================================================
# PLACE SHEET - step 8
#   makes: images/characters/: one picture per recurring place
#   Style comes from Part 2.
# =============================================================================
PLACE_SHEET_VARIABLES = {
    # -- shared style and storytelling (Parts 2 and 3)
    "style": VIDEO_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "view": "Wide establishing view, empty of people, soft daylight",
    # -- filled in by pipeline.py: leave as they are
    "looks": AUTOMATIC,
}
PLACE_SHEET_PROMPT = """\
{view}.
{looks}
{style}"""


# =============================================================================
# SCENE IMAGE - step 9, drawn from the sheets
#   makes: images/scene_001.jpg ...
#   The scene's own words come from step 5.
# =============================================================================
SCENE_IMAGE_VARIABLES = {
    # -- numbers and wording of this prompt only: change them here
    "keep": "facial features, skin tone, hair, ornaments and clothing",
    "expression": "subtle, natural and lifelike",
    # -- filled in by pipeline.py: leave as they are
    "who": AUTOMATIC,                      # "the first image shows Shiva; ..."
    "scene": AUTOMATIC,                    # the scene's own prompt from step 5
}
# Added after the names when a scene shows two or more people of the character sheets.
SEVERAL_PEOPLE = ("Each person wears only the clothing, crown and ornaments of their own sheet; nothing passes "
                  "from one person to another")
SCENE_IMAGE_PROMPT = """\
Reference sheets: {who}. Keep each person's {keep}, and the look of each object and place, exactly as shown. Change the \
face to the expression described below, {expression}, and pose them for this scene. Show \
each one once, in one scene, without the sheet layout.
{scene}"""


# =============================================================================
# SCENE WITHOUT SHEETS - step 9, only when the sheets cannot be used
#   makes: images/scene_001.jpg ...
#   Style comes from Part 2.
# =============================================================================
SCENE_WITHOUT_SHEETS_VARIABLES = {
    # -- numbers and wording of this prompt only: change them here
    "expression": "subtle, natural and lifelike",
    # -- filled in by pipeline.py: leave as they are
    "characters": AUTOMATIC,               # short descriptions from step 4
    "scene": AUTOMATIC,
}
SCENE_WITHOUT_SHEETS_PROMPT = """\
Characters: {characters}
Their facial expressions are {expression}.
{scene}"""


# =============================================================================
# ENDINGS - step 9
#   makes: added to every scene prompt
#   The same words for every scene, so that all pictures match.
# =============================================================================
# The art style and what must not appear.
IMAGE_ENDING = VIDEO_STYLE + """ \
One single continuous cinematic frame, natural hands, no text, no captions, no watermark, no split panels"""

# Last resort when the image service refuses a scene.
SCENERY_ONLY_PROMPT = "Wide establishing shot of the location, no people."


# =============================================================================
# PICTURE CHECK - after every sheet, scene picture and the thumbnail
#   makes: 00_review.md and, for serious faults, a new picture
#   Switches: CHECK_PICTURES and PICTURE_RETRIES in pipeline.py
# =============================================================================
CHECKER_PROMPT = """\
You check work for a professional video about sacred stories. You are precise and fair: you report
what a viewer would notice, not what a perfectionist could wish for. You describe only what you
really see. You answer with JSON and nothing else."""

PICTURE_CHECK_VARIABLES = {
    # -- shared style (Part 2)
    "deity_rules": DEITY_RULES,
    "modesty": MODESTY,
    # -- filled in by pipeline.py: leave as they are
    "kind": AUTOMATIC,                     # scene picture, character sheet, thumbnail ...
    "others": AUTOMATIC,                   # which reference sheets follow the picture
    "wanted": AUTOMATIC,                   # the prompt the picture was drawn from
}
PICTURE_CHECK_PROMPT = """\
The first image is a new {kind}. {others}
It was drawn from this description:
---
{wanted}
---
Check it:
1. Bodies: extra, missing or fused arms, hands, fingers, legs or heads; melted or crooked faces or
   eyes. A deity may have exactly the number of arms and heads that the description names.
2. People: the same person twice in one scene; someone who clearly does not look like their
   reference sheet (face, age, skin colour, hair, clothing, ornaments).
3. Tradition: {deity_rules}
   On a reference sheet the wrong emblem or weapon in a deity's hand is always serious, because
   every later picture copies it.
4. Modesty: {modesty}
5. Expression: a smile or grin that the description does not give a reason for; a face that shows
   the opposite of what is described.
6. Look: cartoon, 3D-game or doll-like faces; modern things; written words, watermarks, frames or
   several pictures in one.
7. Content: the main person, the main action or an important object is missing.
8. Reading: the eye does not find the main person or action at once, a face is cut off by the edge, or
   nobody could guess without words what happens. At most minor.
- Someone wears clothing, a crown, necklaces or other ornaments that belong to another person's sheet:
  always serious.
Severity:
- serious: most viewers would notice it at once, or a devotee would be hurt by it.
- minor: visible only on a close look, or a detail of the description that differs.
In doubt, choose minor. Small or distant figures and hidden fingers are not faults.
For every serious problem write a "fix": at most 20 words that say what the picture must SHOW, never
what it must not show, for example "his right hand has five separate fingers around the trident".
Answer only with JSON, with an empty list if the picture is good. "empty_side" is the calmer half of
the picture, where words could stand without covering a face:
{{"problems": [{{"severity": "serious", "problem": "what is wrong", "fix": "what to show"}}], "empty_side": "left"}}"""

# --- Added in front of the image prompt when a picture is drawn again
REDRAW_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "fixes": AUTOMATIC,                    # the "fix" texts of the check
    "prompt": AUTOMATIC,                   # the same prompt as before
}
REDRAW_PROMPT = """\
Most important: {fixes}.
{prompt}"""


# #############################################################################
#   PART 8   ANIMATION
# #############################################################################
# The clip starts from the finished picture, so these describe only the movement.


# =============================================================================
# ANIMATION - step 11
#   makes: video/clips/: one moving clip per scene
#   The movement itself is the Motion line of step 5.
# =============================================================================
ANIMATION_VARIABLES = {
    # -- numbers and wording of this prompt only: change them here
    "faces": ("Faces stay alive but restrained: slow blinks, soft breathing, tiny shifts of the "
              "eyes and brows. Every mouth keeps exactly the shape it has in the picture"),
    "pace": "slow, graceful and natural, with real weight in cloth, hair, water and fire",
    "keep": ("faces, skin colour, number of arms and fingers, ornaments, forehead marks, clothing, "
             "held objects and art style"),
    # -- filled in by pipeline.py: leave as they are
    "motion": AUTOMATIC,                   # the scene's Motion line from step 5
    "expression": AUTOMATIC,               # the scene's Expression line from step 5
}
ANIMATION_PROMPT = """\
One continuous shot that begins exactly with this picture. {motion}
Expression: {expression}. {faces}.
Movement is {pace}.
Keep unchanged from the first to the last moment: {keep}. No cuts, no new people or objects, \
no text."""

# Used when a story has no Motion line.
DEFAULT_MOTION = """\
{action} The movement is small and only just begins. Cloth, hair, smoke, water and light move \
gently. The camera pushes in very slowly."""


# =============================================================================
# CLIP CHECK - after every clip
#   makes: 00_review.md and, for serious faults, a new clip
#   Switches: CHECK_CLIPS and CLIP_RETRIES in pipeline.py
# =============================================================================
CLIP_CHECK_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "frame_count": AUTOMATIC,
    "wanted": AUTOMATIC,                   # the prompt the clip was made from
}
CLIP_CHECK_PROMPT = """\
The first image is the approved picture of a scene. The second image shows {frame_count} moments of the
moving clip made from it, in order from left to right and top to bottom. The third image shows four
moments right after each other, where the clip moves most. The clip was asked for like this:
---
{wanted}
---
Compare the moments with the approved picture:
1. A face changes into another person, melts or becomes deformed.
2. Arms, hands, fingers, heads, ornaments or held objects appear, disappear or fuse.
3. Skin colour, clothing, forehead mark or art style changes.
4. People or things appear from nowhere, or written words appear.
5. Someone clearly talks or grins although the description does not say so.
6. The picture jumps to another scene.
7. In the third image a face, hand or object flickers, doubles or bends in a way no body can move.
Severity:
- serious: most viewers would notice it at normal speed.
- minor: anything else. A natural change of pose (a hand that closes or opens, a turned head), a slow
  camera move and changing light are at most minor. Motion blur and small movement are not faults.
For every serious problem write a "fix": at most 20 words that say how it must look during the whole
clip, for example "his four arms keep their exact shape and position".
Answer only with JSON, with an empty list if the clip is good:
{{"problems": [{{"severity": "serious", "problem": "what is wrong", "fix": "how it must look"}}]}}"""


# =============================================================================
# FILM CHECK - once, after the video is put together
#   makes: 00_review.md and video/contact_sheet.jpg
#   Switch: CHECK_PICTURES in pipeline.py
# =============================================================================
FILM_CHECK_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "people": AUTOMATIC,                   # whose character sheets follow the frames
}
FILM_CHECK_PROMPT = """\
The first image shows frames of one finished video, one per scene, in order from left to right and top
to bottom. Above each frame stand the scene number and its start time; these labels are not part of
the video. The other images are the character sheets of: {people}.
Look at the video as a whole:
1. The same person has a clearly different face, age, skin colour, hair or clothing in two scenes. A
   disguise, or a change that belongs to the story, is not a fault.
2. One scene has a clearly different art style, colour or quality from all others.
3. Neighbouring scenes show nearly the same picture, or many scenes have the same size and angle.
4. Subtitles cover a face, run out of the picture, cannot be read against the background, or show
   empty boxes instead of letters.
Severity:
- serious: most viewers would notice it while watching.
- minor: anything else. Point 3 is always minor. A frame without subtitles is not a fault.
Name the scene in "quote".
Answer only with JSON, with an empty list if the video is good:
{{"problems": [{{"severity": "serious", "quote": "Scene 4", "problem": "what is wrong", "fix": "what to do"}}]}}"""


# #############################################################################
#   PART 9   PUBLISHING
# #############################################################################


# =============================================================================
# STEP 13 - YOUTUBE TEXTS
#   makes: 13_youtube.md: search phrases, titles, thumbnail, description, tags, comment, translation
#   Written after the video, because the chapters use its real scene times.
# =============================================================================
STEP_13_VARIABLES = {
    # -- from your story (Part 1)
    "title": TITLE,
    "topic": TOPIC,
    "source": SOURCE,
    "moral": MORAL,
    "genre": GENRE,
    "language": LANGUAGE,
    "second_language": SECOND_LANGUAGE,
    "audience": AUDIENCE,
    "platform": PLATFORM,
    "avoid": AVOID,
    # -- shared style and storytelling (Parts 2 and 3)
    "honorifics": HONORIFICS,
    "respect_rules": RESPECT_RULES,
    "people_style": PEOPLE_STYLE,
    "style": VIDEO_STYLE,
    # -- numbers and wording of this prompt only: change them here
    "phrase_count": 8,                     # search phrases that everything else is built on
    "title_count": 3,
    "title_chars": 60,                     # phones cut longer titles off
    "thumbnail_words": "2 to 4",
    "summary_words": "120 to 180",         # the text of the description that search can read
    "hashtag_count": 3,                    # YouTube shows up to three with the title
    "tag_chars": 450,                      # YouTube allows 500 for all tags together
    # -- filled in by pipeline.py: leave as they are
    "scene_times": AUTOMATIC,              # start time and words of every scene
    "step1": TEXT_OF_STEP_1,
    "step2": TEXT_OF_STEP_2,
    "step4": TEXT_OF_STEP_4,
}
STEP_13_PROMPT = """\
Act as a {platform} packaging specialist for {genre}.
Write what is needed to publish the finished video "{title}".
Topic: {topic}
Source: {source}. Moral: {moral} Audience: {audience}.
Titles, thumbnail text, description and comment are in {language}. Viewers also search in
English letters, so the best known names appear that way too in the description and tags.
Work in this order: first the search phrases, then everything else around them.
Search phrases ({phrase_count}, the most useful first):
- What {audience} would really type or say to find this story: the story's common name, the main
  character with the event, a "why" or "how" question, a festival, temple, river or place that the
  story explains, and the common spelling in English letters. Two to six words each.
- The first one is the main phrase: the best known name of exactly this story.
- Only phrases that this video truly answers. No other stories, no names that do not appear.
Titles ({title_count} different ones, the strongest first):
- At most {title_chars} characters, the best known name near the front.
- One of them is made for search: it contains the main phrase, or nearly all of its words, and
  still opens a question. The others are made for viewers who only scroll past.
- Intriguing: it opens exactly one question, conflict or contradiction and does not give the answer.
- Specific: it names the person and the concrete act, object or price. If the title would also
  fit another story, it is too general.
- Accurate: everything it says happens in the video, and the video fully answers it.
- Each title uses another angle. No filler such as "know the full story".
- No capital-letter shouting, no emojis, no "shocking", no claims that the story is proven history.
Thumbnail:
- One dominant character: the person the first title is about, face and shoulders filling about
  half of the picture. Anyone else is at most a distant shape.
- One strong emotion, the one of the story's decisive moment. It is clearer than in the film,
  because it must read at the size of a stamp, but natural and dignified: name the gaze,
  eyebrows and mouth. No open-mouthed shock face.
- One dramatic element from the same moment, and a simple background with strong contrast. Leave one side empty for the text, and nothing
  important at the bottom right, where the video length is shown.
- Text of {thumbnail_words} words, and a second choice. It fits what the picture shows and adds to the
  first title instead of repeating it: title, text and picture tell one idea together.
- The image prompt is in English, describes the person's looks as in the character
  references, never asks for written words, and ends with this style: {people_style} {style}
Description, ready to paste:
- The first two lines are visible before "more" and in search results: natural sentences that
  contain the main phrase and make one curious.
- Then a summary of {summary_words} words that keeps the ending open. It uses the other search phrases
  where they fit, each once and inside real sentences, never as a list of keywords.
- Then two sentences in {second_language} that name the story, the source, and one friendly
  invitation to comment or subscribe.
- Then the chapters: first 0:00, at least 3, each at least 10 seconds after the one before,
  using only start times from the list below. A chapter name says who and what, because search
  shows chapters too. Leave chapters out if the video is too short.
- The last line has {hashtag_count} hashtags: the story, the main character, the kind of video. Do not use the characters < and >. Invent no links.
Tags, comma separated, at most {tag_chars} characters together, in this order: the main phrase exactly
as above, the other search phrases, the names with their common other spellings and misspellings
in both scripts, the source, and at the end one or two broad ones. Nothing the video does not show.
Pinned comment: one question that is easy and pleasant to answer.
Translation: the first title and a description of 60 to 100 words in {second_language}, written for
people who search in that language, not word for word.
Respect: {respect_rules} Also avoid: {avoid}
Forms of respect: {honorifics}
Call it a story, a legend or a film, never an animation or a cartoon: the pictures look like live action.
FORMAT:
## Search phrases
1. main phrase
2. next phrase
## Titles
1. first title
2. second title
## Thumbnail
**Character:** the exact name from the character references
**Text side:** left or right, the side that stays empty
**Text:** the words on the picture
**Second choice:** other words
**Image Prompt:**
```
the picture
```
## Description
```
everything to paste, with a line such as "0:00 Chapter name" for every chapter
```
## Tags
```
tag, tag, tag
```
## Pinned comment
```
the question
```
## Translated title
```
the title in {second_language}
```
## Translated description
```
the description in {second_language}
```
Scene start times:
---
{scene_times}
---
Story outline:
---
{step1}
---
Narration:
---
{step2}
---
Character references:
---
{step4}
---"""

# Added below the text of step 13, word for word.
UPLOAD_CHECKLIST = """\
## When uploading
- Type the first two or three search phrases into YouTube's search box. If it suggests a more common
  wording for the same story, use that wording in the title, the first line and the tags.
- Upload `video/youtube_video.srt` as subtitles and set the video language.
- Translated title and description: YouTube Studio, Languages, add the language and paste them.
- Thumbnail: `images/thumbnail.jpg`; `images/thumbnail_2.jpg` has the second text, for "Test & compare".
- Answer the question about altered or synthetic content: realistic AI scenes must be declared.
- Set an end screen on the last 5 seconds: nobody speaks there, so it covers nothing.
- Add the video to a playlist and pin the comment above.
- After a few days look at "Traffic source: YouTube search" in Studio: real search words that bring
  viewers belong in the first line of the description."""


# =============================================================================
# THUMBNAIL PICTURE - step 14
#   makes: images/thumbnail.jpg and thumbnail_2.jpg
#   The picture is described by step 13; the words are added by pipeline.py, never by the image model.
# =============================================================================
THUMBNAIL_PICTURE_VARIABLES = {
    # -- numbers and wording of this prompt only: change them here
    "keep": "face, skin tone, hair, ornaments and clothing",
    # -- filled in by pipeline.py: leave as they are
    "who": AUTOMATIC,                      # the character of the thumbnail
    "side": AUTOMATIC,                     # the empty side, left or right
    "scene": AUTOMATIC,                    # the image prompt from step 13
}
THUMBNAIL_PICTURE_PROMPT = """\
The first image shows {who}. Keep the {keep} exactly as shown, but draw a new picture without the \
sheet layout.
{scene}
The {side} side of the picture is calm, dark and empty; the face is on the other side."""



# =============================================================================
# STEP 15 - THE SHORT
#   makes: 15_short.md: a vertical video of SHORT_SECONDS, told anew from the finished script,
#   with its own title, description and tags. Step 16 draws, records and renders it.
# =============================================================================
STEP_15_VARIABLES = {
    # -- from your story (Part 1)
    "title": TITLE,
    "source": SOURCE,
    "era_and_place": ERA_AND_PLACE,
    "language": LANGUAGE,
    "audience": AUDIENCE,
    "avoid": AVOID,
    "seconds": SHORT_SECONDS,
    # -- shared style and storytelling (Parts 2 and 3)
    "narrator_style": NARRATOR_STYLE,
    "honorifics": HONORIFICS,
    "respect_rules": RESPECT_RULES,
    "expression_style": EXPRESSION_STYLE,
    "deity_rules": DEITY_RULES,
    "costume_and_setting": COSTUME_AND_SETTING,
    "modesty": MODESTY,
    # -- numbers and wording of this prompt only: change them here
    "word_limit": SHORT_WORDS,
    "min_words": int(SHORT_WORDS * 0.85),
    "scene_count": SHORT_SCENES,
    "first_words": HOOK_SCENE_WORDS,       # the first sentence, about three seconds
    "title_chars": 50,
    "hashtag_count": 3,
    "tag_chars": 300,
    "max_prompt_chars": 1000,
    # -- filled in by pipeline.py: leave as they are
    "step2": TEXT_OF_STEP_2,
    "step4": TEXT_OF_STEP_4,
}
STEP_15_PROMPT = """\
Act as a YouTube Shorts storyteller for {audience}.
Make one vertical Short of {seconds} seconds from the approved narration of "{title}".
It is not a trailer and not a summary: it tells ONE moment of the story, the one with the most danger,
wonder or feeling, so that it is complete for someone who knows nothing about it.
The words ({min_words} to {word_limit} words in all, in {language}):
- Scene 1 is one sentence of at most {first_words} words. It throws the listener into the danger or
  the impossible act, with the best known name in it. No greeting, no "did you know", no background.
- Scene 2 makes clear what is at stake. From then on every scene brings a new fact, turn or picture,
  joined by "but" or "therefore". Leave out everyone and everything this moment does not need.
- The turn comes in the last third, in the simplest words.
- The question of this moment is answered. The last sentence then opens the larger question that
  the full video answers, and it leads naturally back into the first sentence, because Shorts
  start again by themselves. Never say "watch the full video", "part 2" or "subscribe".
- Short spoken sentences for {narrator_style}. One voice reads everything: name the speaker
  before a quoted line.
- Only events, claims and quoted lines of the approved narration. Do not make them stronger.
- {honorifics}
The pictures ({scene_count} scenes, one picture each, a new one about every {seconds}/{scene_count} seconds):
- Vertical 9:16, seen on a phone: one person, or two close together, large in the picture. The face is
  in the upper half; the lower third shows only cloth, ground, water or sky, because the
  subtitles are there.
- Scene 1 is the strongest picture of all: a close face or one clear impossible sight, understood
  within a second. Neighbouring pictures differ clearly in size, angle or colour of light.
- Describe the visible people briefly from the character references and keep them identical.
- Expression: {expression_style}
- Iconography: {deity_rules}
- Costume and setting: {costume_and_setting} {era_and_place}. Source: {source}.
- Modesty: {modesty}
- In English. One still image, one place, one action; no written words. The software adds the
  art style. Say what is seen, not what is absent.
The texts for YouTube, in {language}:
- Two titles of at most {title_chars} characters: the best known name and the danger or question of this one
  moment, true to the Short, and different from "{title}".
- Description: one or two natural sentences with the name of the story as people search for it, also in
  English letters, then {hashtag_count} hashtags. No links.
- Tags: comma separated, at most {tag_chars} characters: story, names, common spellings in both scripts.
- Pinned comment: one sentence that leads to the full story on the channel, and an easy question.
Respect: {respect_rules} Also avoid: {avoid}
FORMAT:
## Titles
1. first title
2. second title
## Description
```
text and hashtags
```
## Tags
```
tag, tag, tag
```
## Pinned comment
```
the comment
```
## Scenes
### Scene 1: Short name
**Narration:** the words spoken during this picture, on one line, in {language}
**Characters:** exact names from the character references, comma separated, or None
**Objects:** exact names of the recurring objects and places seen, comma separated, or None
```
Framing: vertical, shot size and angle, and how large the face is
Subject: who is visible and how each one looks (face, hair, clothing, colours)
Expression: for each visible character: gaze, eyelids, eyebrows, mouth; or None
Action: the single primary action with hands and posture
Setting: location, time of day, background
Lighting: direction, colour and mood of the light
Motion: one small movement of each visible character, what moves around them, one slow camera move
```
Each field stays on one line. All fields except Motion together: at most {max_prompt_chars} characters.
Approved narration:
---
{step2}
---
Character references:
---
{step4}
---"""

# Added below the text of step 15, word for word.
SHORT_CHECKLIST = """\
## When uploading the Short
- File: `short/video/youtube_short.mp4`. It is vertical and shorter than 3 minutes, so YouTube treats it
  as a Short by itself.
- Publish the full video first. Then in YouTube Studio: Content, this Short, Related video, choose the
  full video. This is the link that viewers can tap (it needs the "advanced features" of the channel).
- Answer the question about altered or synthetic content the same way as for the full video.
- Pin the comment above. In Studio, compare "Viewed vs. swiped away": if many swipe, the first
  sentence or the first picture is too slow."""


# #############################################################################
#   PART 10   CORRECTIONS
# #############################################################################
# Sent when an answer has to be written again.


# =============================================================================
# REPAIR - the answer cannot be used
#   makes: a new answer
#   Written from scratch.
# =============================================================================
REPAIR_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "reasons": AUTOMATIC,                  # what was wrong with the first answer
}
REPAIR_PROMPT = """\
REPAIR INSTRUCTION: Your previous output failed validation for these reasons: {reasons}. \
Regenerate the COMPLETE deliverable from scratch, fixing every issue, and end with the \
final required section."""


# =============================================================================
# TUNE - the answer is good except for one thing
#   makes: a corrected answer
#   Used for length, facts and names.
# =============================================================================
TUNE_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "reasons": AUTOMATIC,
    "previous": AUTOMATIC,                 # the answer to correct
}
TUNE_PROMPT = """\
CORRECTION: Below is your previous version. It is good except for this: {reasons}. \
Correct that and keep everything else as it is, in the same FORMAT: above all the opening, \
the climax, who says what, and the ending with its moral. Give the COMPLETE \
corrected deliverable, without comments.
Previous version:
---
{previous}
---"""


# =============================================================================
# TOO LONG - the answer was cut off
#   makes: a new answer
#   Sent with a higher limit.
# =============================================================================
TOO_LONG_PROMPT = """\
NOTE: Your previous attempt was cut off by the token limit. Regenerate the COMPLETE \
deliverable from scratch, ending with the final required section. Keep it tight and \
well-organised."""
