"""
prompts.py - the chapter, the style and every prompt of pipeline.py (your final script -> video audiobook)

  PART 1   THE CHAPTER  change for every video
  PART 2   STYLE        pictures, respect, music
  PART 3   NUMBERS      worked out from your script
  Then the prompts: SYSTEM, scenes, characters, picture prompts, sound plan, pictures, checks,
  animation, YouTube texts, corrections.
"""

# #############################################################################
#   PART 1   THE STORY
# #############################################################################
# Change this for every new video.
# Not sure about a field? Write "as told in the source" and the AI follows the source.
import re
import unicodedata
from pathlib import Path

TITLE = "The Discovery of the Absolute Ego - Kashmiri Shaivism"     # also the name of the output folder

TOPIC = """\
Utpaladeva and the question of the true I: the changing ego and the continuous awareness beneath it, in Kashmiri Shaivism."""

# The scripture, epic or regional tradition, as exactly as you know it. Versions differ:
# naming one keeps the AI from mixing them. The fact check compares the script with it.
SOURCE = "Kashmiri Shaivism: Utpaladeva, and the Spandakarika with Kallata's commentary"

# The key events in order. The more exact this is, the more faithful the story will be.
STORY_CONTEXT = """\
A philosophical reading: what is the I? Earlier schools held the ego to be relative. States such as happiness and sorrow come and go, while one continuous awareness threads through them."""

MAIN_CHARACTERS = "Utpaladeva, an elderly Kashmiri Shaiva philosopher of the tenth century; a young seeker"
ERA_AND_PLACE = "Tenth-century Kashmir: mountain valleys, a lamp-lit stone hermitage, lakes, palm-leaf and birch-bark manuscripts"
MORAL = "Beneath the changing sense of I there is a continuous awareness."
TONE = "calm, contemplative and luminous"
AVOID = "blood, gore, sexual imagery, written words or letters in the pictures"                # anything this video must not show or say
GENRE = "Indian Tantra and philosophy audiobook"

# --- length and language
SCENE_SECONDS = "10-14"                    # how long one picture stays on screen
LANGUAGE = "English"
DIALOGUE_LANGUAGE = "English"
LANGUAGE_CODE = "en"                     # hi ta te kn ml mr bn gu pa or as ur ne sa en, or None;
                                         # change LANGUAGE, DIALOGUE_LANGUAGE and this together
SECOND_LANGUAGE = "Hindi"              # title and description are translated for viewers who
                                         # use YouTube in this language; for an English video: "Hindi"
# How the voice reads Sanskrit words; the script and subtitles keep the first spelling.
PRONUNCIATION = {
    "Utpaladeva": "Ut-pala-deva", "Spandakarika": "Spunda-kaa-rika", "Kallata": "Kulla-ta",
    "ahamkara": "a-hum-kaara",
    "Māyā-Shakti": "Maa-yaa Shakti", "Chit": "Chitt", "Samvid": "Sum-vid",
    "Chaitanya": "Chai-tun-ya", "Amanah": "Ama-nuh", "Jagrat avastha": "Jaa-grut ava-stha",
    "Svapna avastha": "Swup-na ava-stha", "Sushupti": "Su-shup-ti", "Anubhava": "Anu-bha-va",
    "Abhinavagupta": "Abhi-nava-gupta", "Kṣemarāja": "Kshema-raaja", "Ksemaraja": "Kshema-raaja",
    "Pratyabhijñā": "Prat-ya-bhig-ya", "Pratyabhijna": "Prat-ya-bhig-ya", "Spanda": "Spun-da",
    "Prakāśa": "Pra-kaa-sha", "Prakasha": "Pra-kaa-sha", "Vimarśa": "Vi-mar-sha", "Vimarsha": "Vi-mar-sha",
    "Śiva": "Shiva", "Śakti": "Shakti", "Śaiva": "Shai-va", "Śaivism": "Shai-vism", "Kālī": "Kaa-lee",
    "Tripurā": "Tri-pu-raa", "Kuṇḍalinī": "Kun-da-li-nee", "Prāṇa": "Praa-na", "Mudrā": "Mud-raa",
    "Tantrāloka": "Tan-traa-lo-ka", "Vijñānabhairava": "Vig-nyaa-na-bhai-ra-va", "Śivasūtra": "Shiva Soot-ra",
    "Vedānta": "Ve-daan-ta", "Sāṃkhya": "Saan-khya", "Puruṣa": "Pu-ru-sha", "Prakṛti": "Pra-kri-ti",
    "Āgama": "Aa-ga-ma", "Upaniṣad": "U-pa-ni-shad", "Turīya": "Tu-ree-ya", "Māyā": "Maa-yaa",
}
AUDIENCE = "Adults interested in Indian Tantra and philosophy"
PLATFORM = "YouTube"

# Speaking speed sets the script length. Languages with long words need fewer of them.
# Hindi and Tamil are measured; the others are estimates. After step 10 the pipeline prints
# the real speed of your voice, so you can correct the number here.
LANGUAGE_SPEED = {"hi": 140, "ur": 140, "pa": 135, "en": 140, "gu": 125, "bn": 120, "as": 115,
                  "or": 115, "mr": 115, "ne": 115, "kn": 90, "te": 90, "ta": 85, "ml": 75,
                  "sa": 90, "kok": 115, "doi": 135, "sd": 135, "ks": 130}

# --- your final script ------------------------------------------------------
# Plain UTF-8 text. A blank line starts a new paragraph (with a short pause), a line "# Heading"
# starts a new section. Everything is spoken; brackets become commas. The length of the video
# follows from the number of words.
SCRIPT_FILE = "script.txt"


def load_script(name: str) -> list:
    """[(section title, [paragraphs])]. A section ends at a "# Heading" or after about 350 words."""
    path = Path(__file__).resolve().parent / name
    if not path.is_file():
        return []                                    # pipeline.py reports it
    raw = unicodedata.normalize("NFC", path.read_text(encoding="utf-8-sig"))

    split: list = []

    def rejoin(m: re.Match) -> str:       # a word broken at a line end by PDF or Word
        whole = m.group(1) + m.group(2)
        known = m.group(2)[0].islower() and re.search(rf"\b{whole}\b", raw, re.I)
        if not known and m.group(2)[0].islower():
            split.append(f"{m.group(1)}-{m.group(2)}")
        return whole if known else f"{m.group(1)}-{m.group(2)}"
    body = re.sub(r"(\w+)-[ \t]*\n[ \t]*(\w+)", rejoin, raw)
    body = re.sub(r"[ \t]*\[\d{1,3}(?:[ ,\u2013-]+\d{1,3})*\]", "", body)      # footnote marks [12]
    def removed(m: re.Match) -> str:
        SCRIPT_WARNINGS.append(f"Removed as a citation or number, not read aloud: {m.group(0).strip()}")
        return ""
    # short brackets that are clearly references, superscript note marks, lines with only a page number
    body = re.sub(r"[ \t]*\((?=[^()]{0,60}\))(?=[^()]*(?:\bibid\b|\bop\. ?cit\b|\bpp?\. ?\d|[A-Z]\w{0,14}\.? \d+/\d+|"
                  r"[A-Z][\w.-]+,? (?:1[6-9]|20)\d\d[a-z]?(?=[,;:)])))[^()]*\)", removed, body)
    body = re.sub(r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]+", removed, body)
    body = re.sub(r"(?m)^[ \t]*\d{1,4}[ \t]*$\n?", removed, body)
    if split:
        SCRIPT_WARNINGS.append("Check these words split at a line end: " + ", ".join(split[:8]))

    sections, title, paragraphs, lines = [], "", [], []
    part = 1

    def paragraph() -> None:
        text = " ".join(lines)
        text = re.sub(r"\s*[(\[]\s*", ", ", text)                 # brackets would be left unspoken
        text = re.sub(r"\s*[)\]]", ",", text)
        text = re.sub(r",(?=\s*[,.;:!?])", "", text).strip(" ,")
        if text:
            paragraphs.append(text)
        lines.clear()

    def section() -> None:
        nonlocal part
        paragraph()
        if paragraphs:
            sections.append((f"{title} ({part})" if title and part > 1 else title, list(paragraphs)))
            part += 1
        paragraphs.clear()

    for line in body.splitlines() + [""]:
        line = line.strip()
        if re.fullmatch(r"[-*_=]{3,}", line):
            line = ""
        if line.startswith("#"):
            section()
            title, part = line.lstrip("# ").strip(), 1
        elif not line:
            paragraph()
            if sum(len(p.split()) for p in paragraphs) >= 350:
                section()
        else:
            lines.append(line)
    section()
    return sections


SCRIPT_WARNINGS: list = []
SCRIPT_SECTIONS = load_script(SCRIPT_FILE)
SCRIPT_WORDS = sum(len(p.split()) for _, ps in SCRIPT_SECTIONS for p in ps)
DURATION_MIN = round(SCRIPT_WORDS / LANGUAGE_SPEED.get(LANGUAGE_CODE, 130), 1)     # minutes


# #############################################################################
#   PART 2   SHARED STYLE
# #############################################################################
# Stays the same for all your videos.
# Each text says which prompts use it.

# --- Faces -----------------------------------------------------------------
# used by: steps 3, 4, 5, 7, 15
EXPRESSION_STYLE = """\
Subtle, natural and deeply composed, with realistic micro-expression in the eyes, eyelids, \
eyebrows and corners of the mouth. One clear emotion per face at low intensity; only a major \
philosophical turning point or realization may be one step stronger. Each scene shows a \
distinct inner state—absorption, quiet inquiry, awe, steadiness, compassion or resolve. The \
mouth is level and relaxed by default. A smile appears only when the narration clearly calls \
for warmth, blessing or gentle amusement, stays faint, and occurs in at most one scene in \
five; wisdom, devotion, power and detachment show in steady eyes and an unlined brow rather \
than a smile. In scenes with quoted speech, the speaker's lips are slightly parted; all \
others keep their lips closed and at rest. Eyes are softened, half-lowered, focused on a \
flame, yantra or horizon, or gently reflective—never wide or startled. Figures look past \
the camera toward what holds their attention. Wrathful forms such as Bhairava or Kali \
retain their traditional fierce, awe-inspiring dignity without distortion or caricature."""

# used by: steps 1, 3, 6
EMOTION_PALETTE = """\
the nine rasas: love, gentle humour, sorrow, anger, courage, fear, aversion, wonder, peace"""

# --- Look of the pictures --------------------------------------------------
# used by: all pictures, step 13
VIDEO_STYLE = """\
Semi-realistic epic cinematic digital concept art, painterly realism inspired by grand Indian \
period cinema and temple sculpture, richly textured bronze, antique gold and carved stone, \
volumetric crepuscular god rays through incense smoke and mist, dramatic chiaroscuro rim lighting, \
warm amber, burnt sienna and deep indigo palette, atmospheric depth of field, subtle cinematic \
vignette, high detail, 16:9 widescreen framing."""

# used by: all pictures with people, step 13
PEOPLE_STYLE = """\
Dignified Indian faces with natural human proportions, realistic skin texture, weathered fabric \
and finely embossed traditional ornaments, calm intense eyes, subtle volumetric rim light on hair \
and shoulders."""

# used by: steps 3, 5
SHOT_GUIDE = """\
Cinematic, monumental 16:9 frames built on scale, depth and chiaroscuro contrast: low-angle \
wide silhouettes of stone sanctums, Himalayan ridges or lone seekers backlit by low amber \
sunbeams through mist and incense smoke; oil-lit interiors with deep shadows and warm diya \
rim light on carved stone, brass, ash and weathered palm-leaf folios with soft blank grain; \
overhead symmetrical shots of carved yantras, mandalas, lotus geometry and still dark water \
reflections; luminous gold or cool indigo accents against earthy ochre and charcoal to \
evoke subtle energy, awareness and inner fire; and layered misty vision compositions softly \
edged in warm white-gold haze for remembered or contemplative states. Close-ups linger on \
hands in mudras, lamp flames, water ripples or dignified eyes, with shadowed, uncluttered \
space along the lower edge. A deity or practitioner appears in about one scene in three, \
keeping the remaining scenes monumental and symbolic. Neighbouring scenes vary in subject, \
shot size (wide, medium, close-up) and camera angle."""

# used by: step 3
# What the animation can do in a few seconds without distorting faces.
CAMERA_MOVES = """\
still camera, slow push in, slow pull back, slow pan left, slow pan right, slow tilt up, \
slow tilt down"""


# --- Tradition and respect -------------------------------------------------
# used by: steps 4, 5, 7, 15, picture check
DEITY_RULES = """\
Every deity, sage, asura and sacred animal has the traditional iconography of the source: skin \
colour, number of arms and heads, crown or matted hair, forehead mark, what each hand holds, \
and the vahana. The exact number is stated when there are more than two arms or one head. \
Gods and goddesses look like real, dignified adults with calm dark eyes of natural size, unless tradition \
shows them otherwise, such as white-bearded Brahma, elephant-headed Ganesha or fierce Kali. \
Vishnu, Rama and Krishna have skin of a soft sky-blue tone with a warm glow (words \
like dusky, grey or green come out as stone). Forehead marks appear only where the tradition \
has them: usually a vertical U-shaped sandal tilak with a red centre line for Vishnu, his avatars \
and devotees, three horizontal ash lines for Shiva and his devotees, a red bindi for goddesses \
and married women. Indra is known by his tall crown, royal ornaments and golden skin and has \
empty hands: image models draw his vajra as a trident or a mace, the emblems of others. Dignity always comes before spectacle. Shiva: ash-smeared skin, matted locks in a topknot with a crescent \
moon, trishul, damaru, rudraksha mala, tiger skin at the waist, calm meditative face. Shakti: traditional \
Indian dress in vermilion and red, lotus, mirror, serpent energy, compassionate and dignified. Bhairava: \
the fierce form of Shiva, shown with dignity and without gore. Hand gestures are traditional mudras."""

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
NARRATOR_STYLE = "a calm, scholarly, meditative reader: unhurried, clear and warm"

# used by: steps 3, 6
MUSIC_STYLE = "tanpura drone, temple bells, conch shell, damaru, soft mantra ambience; no modern music"

# used by: steps 6, 7
# What pipeline.py really makes, so that the plans can be carried out.
PRODUCTION_FACTS = """\
one narrator voice reads everything, dialogues included; every scene is one picture, animated \
into a silent clip of a few seconds; scenes change with a 0.4-second crossfade; one music track \
plays softly and evenly under the voice and rises only after the last word; sound effects, if \
switched on, are few and short"""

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
#   PART 3   NUMBERS
# #############################################################################
HOOK_SCENE_SECONDS = "8-12"              # length of the scenes of the opening section
EFFECT_COUNT = max(3, min(24, round(DURATION_MIN * 3)))        # sound effects, if switched on

# --- Worked out from the settings above: nothing to edit here ----------------------
WORDS_PER_MINUTE = LANGUAGE_SPEED.get(LANGUAGE_CODE, 130)

# How many scenes (and pictures) the video gets: length divided by SCENE_SECONDS.
_SECONDS = [float(s) for s in SCENE_SECONDS.split("-")]
FEWEST_SCENES = max(3, round(DURATION_MIN * 60 / max(_SECONDS)))
MOST_SCENES = max(4, round(DURATION_MIN * 60 / min(_SECONDS)))
# Seconds without speech: ending, gaps between sections and dramatic pauses.
SILENT_SECONDS = 6.5 + 1.5 * min(DURATION_MIN, 12)
FEWEST_SCENE_WORDS = round(min(_SECONDS) * WORDS_PER_MINUTE / 60)     # spoken in one scene
MOST_SCENE_WORDS = round(max(_SECONDS) * WORDS_PER_MINUTE / 60)
HOOK_SCENE_WORDS = round(float(HOOK_SCENE_SECONDS.split("-")[-1]) * WORDS_PER_MINUTE / 60)


# Placeholders that pipeline.py replaces while it runs:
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
You are part of a professional YouTube animation production pipeline for illustrated audiobooks on
Indian Tantra and philosophy: teachings read aloud, with contemplative pictures.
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


# Asks a second time, with fresh eyes, whether the script is true to its source.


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
    "theme": f"{TOPIC}: {STORY_CONTEXT}",
    "step2": TEXT_OF_STEP_2,
}
STEP_3_PROMPT = """\
Act as a storyboard planner for contemplative documentary films on Indian philosophy.
Convert the final narration below into a chronological scene breakdown. The pictures evoke the ideas:
invent no plot, conflict, dialogue or events.
Tone: contemplative, respectful and philosophical. Draw on Tantric and Indian imagery where it fits the
words: yantra, mandala, sacred geometry, kundalini, Shiva-Shakti, inner fire, lotus, temple, ash,
rudraksha, damaru, trishul. No sensationalism, eroticism or modern Western occult cliches.
Requirements:
- Divide narration into visually meaningful scenes.
- Every scene must match specific narration lines.
- Give each scene one primary visual event.
- Make {fewest_scenes} to {most_scenes} scenes from the narration below, each about {scene_seconds} seconds long, which
  is {fewest_words} to {most_words} spoken words. Join short neighbouring sentences into one scene; split any
  passage longer than that, also between a sentence and the dialogue after it.
- In the first section a scene lasts {hook_seconds} seconds, at most {hook_words} words. It opens
  quietly on one clear, luminous image of the chapter's theme.
- Within that number, start a new scene when the place, the action or the feeling changes.
- Keep place, time of day, clothing and objects continuous from scene to scene.
- The picture tells something the words do not: a reaction, a consequence, a clue, the size of
  a place, the distance between two people. If the narrator speaks of the limits of the mind, show
  a lamp flame seen in rippled water, not simply a person thinking. It adds no new event and never
  contradicts the narration.
- Where an image or symbol returns in the text, let it return in the pictures, recognisably.
- Each scene is shown as ONE picture that then moves for a few seconds: one place, one
  moment, one action that can begin there. No montages, split screens, title cards or written text.
- At most {max_faces} characters with a readable face per scene; anyone else is a distant crowd.
- Places and period: {era_and_place}. Events as in {source}.
- Name every character the same way throughout, in Latin letters, and name the form if there
  are several, such as "Young Practitioner" and "Practitioner".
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
and follows the thought of the chapter (choose from {emotions}). Do not repeat the same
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
Theme of the chapter: {theme}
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
    "theme": f"{TOPIC}: {STORY_CONTEXT}",
    "step2": TEXT_OF_STEP_2,
    "step3": TEXT_OF_STEP_3,
}
STEP_4_PROMPT = """\
Act as a professional film costume and character designer who knows Indian iconography.
Using the narration and scene breakdown below, create consistent visual character references.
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
- The faces are those of distinct, believable persons as a painter would draw them: ordinary-sized eyes, natural
  asymmetry, signs of age and of the life they lead.
- Expressions: how THIS face shows each emotion it has in the scenes, one short line per
  emotion naming eyes, eyebrows and mouth. Style: {expression_style}
Also define the objects, animals and places that must look the same in two or more scenes, at
most {max_objects} in total, the most important ones first. One block is one place: a forest and a hut in
it are two places. What a character always holds belongs to the character, not to an object.
What a person wears belongs to that person's block, never to an object.
One object block is one single thing, not a set.
Under the heading of every object block write **Size:** handheld (a person can lift it in one or two hands)
or **Size:** large (furniture size or bigger).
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
Theme, narration and scene breakdown:
---
Theme:
{theme}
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
    "example_expression": ("eyes calm and half lowered, brow relaxed, lips softly closed, "
                           "gaze resting on the lamp flame"),
    "max_prompt_chars": 1000,              # more would be cut off by the image model's limit
    # -- filled in by pipeline.py: leave as they are
    "scene_range": AUTOMATIC,              # e.g. 1-20, long stories go in parts
    "step3": TEXT_OF_STEP_3,
    "step4": TEXT_OF_STEP_4,
}
STEP_5_PROMPT = """\
Act as an expert AI image prompt engineer for contemplative documentary films on Indian Tantra and philosophy.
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
6. Keep true sizes and depth. Show how big a thing is by what stands beside it (a hand, a step, a shelf, a
   seated person), never by numbers, percentages or parts of the frame. When a hand-sized object is the
   subject, use a close-up or medium shot with its surface and surroundings; never make it the subject of a
   wide landscape or hall. In wider shots it is one modest thing among larger ones. Give a foreground, a
   middle and a distance in one perspective. Describe a recurring hand-sized object with the same words
   (material, colour, shape) in every scene that shows it.
7. Ask only for what one still picture can show clearly. Show an idea through large, plain, visible things:
   light, water, posture, gaze, a doorway, a landscape. Do not let the meaning depend on exact geometry,
   counted items, particular reflections, a slight lean or tilt, or an exact finger position. A yantra or
   mandala is a carving or floor design seen at an angle, partly in shadow, never a flat diagram that must be
   exact.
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
    "expression": "subtle, calm and dignified",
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
each one once, in one scene, without the sheet layout. A sheet shows an object enlarged: in the scene it has its true
small size beside people, walls and floor, in the same perspective as the room.
{scene}"""


# For scenes that show only places and objects: no word about people, or they get drawn.
SCENE_OBJECTS_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "who": AUTOMATIC,
    "scene": AUTOMATIC,
}
SCENE_OBJECTS_PROMPT = """\
Reference sheets: {who}. Keep the look of each object and place exactly as shown, drawn at its true small size \
in one single scene without the sheet layout. The place is empty and quiet: stone, objects, light and landscape.
{scene}"""


# =============================================================================
# SCENE WITHOUT SHEETS - step 9, only when the sheets cannot be used
#   makes: images/scene_001.jpg ...
#   Style comes from Part 2.
# =============================================================================
SCENE_WITHOUT_SHEETS_VARIABLES = {
    # -- numbers and wording of this prompt only: change them here
    "expression": "subtle, calm and dignified",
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
You check work for a professional audiobook video on Indian Tantra and philosophy. You are precise and fair: you report
what a viewer would notice, not what a perfectionist could wish for. You describe only what you
really see. You answer with JSON and nothing else."""

PICTURE_CHECK_VARIABLES = {
    # -- shared style (Part 2)
    "deity_rules": DEITY_RULES,
    "modesty": MODESTY,
    "style": VIDEO_STYLE,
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
6. Look: the wanted style is: {style}
   Serious only for a clearly different kind of picture (for example a flat cartoon, anime, or a plain modern
   snapshot where paintings are wanted). More or less painterly or realistic than asked is minor. Also serious:
   Western occult symbols, modern things, written words, watermarks, frames or several pictures in one.
7. Content: the main person, the main action or an important object is missing.
8. Size and depth: compare things only with each other, as the eye does. Serious only when an object looks
   giant or toy-sized beside a person, furniture, a building or the landscape in the same picture, or things
   visibly float or the perspective breaks. Nearer things look larger, and a small object filling much of a
   close-up is normal.
The description is a guide, not a measurement: a different camera distance, framing, position, share of the
frame, hand placement, or the direction of a flame or smoke is minor at most.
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

# For scenes without people: any word about faces makes the clip model bring a person in.
ANIMATION_OBJECTS_VARIABLES = {
    # -- filled in by pipeline.py: leave as they are
    "motion": AUTOMATIC,
}
ANIMATION_OBJECTS_PROMPT = """\
One continuous shot that begins exactly with this picture. {motion}
This is a quiet still life: only flame, smoke, water, mist, leaves, light and the camera move, slowly and \
gently. Every object, wall and stone stays exactly as in the picture, from the first to the last moment."""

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
moving clip made from it, in order from left to right and top to bottom. The clip was asked for like
this:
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
Severity:
- serious: most viewers would notice it at normal speed.
- minor: anything else. A natural change of pose (a hand that closes or opens, a turned head), a slow
  camera move and changing light are at most minor. Motion blur and small movement are not faults.
For every serious problem write a "fix": at most 20 words that say how it must look during the whole
clip, for example "his four arms keep their exact shape and position".
Answer only with JSON, with an empty list if the clip is good:
{{"problems": [{{"severity": "serious", "problem": "what is wrong", "fix": "how it must look"}}]}}"""


# --- Once, on the finished video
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
    "theme": f"{TOPIC}: {STORY_CONTEXT}",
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
- What {audience} would really type or say to find this teaching: the chapter's central concept, the
  text or author, the tradition, a "what" or "why" question, and the common spelling of Sanskrit terms
  in English letters. Two to six words each.
- The first one is the main phrase: the best known name of exactly this teaching.
- Only phrases that this video truly answers. No names or concepts that do not appear.
Titles ({title_count} different ones, the strongest first):
- At most {title_chars} characters, the best known name near the front.
- One of them is made for search: it contains the main phrase, or nearly all of its words, and
  still opens a question. The others are made for viewers who only scroll past.
- Inviting: it opens one real question of the chapter, without drama or exaggeration.
- Specific: it names the concept, and the text or tradition. If the title would also fit another
  chapter, it is too general.
- Accurate: everything it says happens in the video, and the video fully answers it.
- Each title uses another angle. No filler such as "know the full story".
- No capital-letter shouting, no emojis, no "shocking", no claims of powers, cures or proven results.
Thumbnail:
- One dominant character: the person the first title is about, face and shoulders filling about
  half of the picture. Anyone else is at most a distant shape.
- One clear, calm expression that fits the chapter's central insight. It is clearer than in the film,
  because it must read at the size of a stamp, but natural and dignified: name the gaze,
  eyebrows and mouth. No open-mouthed shock face.
- One symbol of the central idea (lamp flame, yantra, lotus), and a simple background with strong contrast. Leave one side empty for the text, and nothing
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
Call it an audiobook or an illustrated reading; the pictures are paintings, so never call it live action.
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
Theme:
---
{theme}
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
- Answer the question about altered or synthetic content: say that the pictures are AI-made illustrations.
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


# Added below the text of step 15, word for word.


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
every fact and name, the order of ideas, and the ending. Give the COMPLETE \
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
