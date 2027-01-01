---
name: aura-video
description: Makes a cinematic "Aura" Short with the user's own hero, villain and story - one calm hero, a giant threat, silence, one tiny movement, then a sky-sized power. Brings the characters, camera, effects, voices, sound and editing. Use when the user types "set me up", "make my character", "make my villain", "here is my story", "make the pictures", "make the video" or "fix this", or says "aura", "aura video" or "aura farming".
---

# Aura film

A small film. The user brings the **hero, the villain and the story**. This skill brings everything else.

They are often beginners. Run every command yourself, use short plain words, show no code and no error text, and say after each step what they can type next. Wait for a clear yes where it says so.

| They type | You do |
|---|---|
| set me up | `python kit.py setup`. It only looks. Name what is missing, its size and where it comes from, and ask before installing. Then `python kit.py setup all` (helpers and free voices, about 550 MB). Blender 4.2 or newer comes from blender.org |
| make my character | Hero first, see "Who and where" |
| make my villain | The same, in their words. Never pick one for them |
| here is my story | Write the script, **wait for a yes** |
| make the pictures | One picture of every shot, look at them yourself, fix, then show them |
| make the video | The small film first, then the full one |

## What makes it work

A film is 15 to 60 s long with few words. Short lines: the hero says 1 to 4 words at a time.

Their story comes first. The list below is one shape that works; a rival at school, a storm, a race or a goodbye works too. Use the big army, the chains and the giant king **only when they ask for them**.

1. **Hero in picture 1**, alone, calm, walking or standing. One strong colour in a grey world.
2. **A threat that is really frightening.** Huge, dark, backed by hundreds.
3. **It asks three times, louder each time.** The hero answers in 1-4 bored words. This takes 15 s or more. Don't rush it.
4. **One tiny movement**, close, almost silent.
5. **The power is bigger than the place.** Not people falling over: the sky, gravity, the rain, the sea. 8 s or more, no words,
   each picture wider than the last. Ask: is this the biggest thing I can show?
6. **The threat becomes funny.** The giant begs.
7. **It was for something small and kind.** Last line leads into the first.

Use the user's own idea and keep it. This list is the order, not the story: what the hero hides, the tiny movement and the power must come from *their* story, so that no two films look alike.
Never copy other channels' heroes, scenes or sentences. Never promise views or money.

## Who and where

**Hero.** Ask four things: how do they look, what do they wear, which colour is their aura, what are they hiding? Write `characters/<name>.json` (all words: `characters/WORDS.md`, start from `kai.json`), then `python kit.py character <name>`.
It makes the face with about 20 expressions, real Roblox hair, clothes and aura, and a page with the character from all sides. Look at it, fix it, show it, change it until they say yes.
**Villain.** Anybody or anything, in their words: a bully, a teacher, a rival, a monster, a shadow, a giant. Start from `morrow.json`. `size`: 1 a person, 1.5 a big one, 3.6 a giant. Or no villain at all.
In a film: `one("<name>", face="<name>_talk", pose=..., pow=...)`. Heroes stand at (0, 6, 0), villains at (0, -20, 0).

**Places:** `WORLD =` (behind most of them `_night` works too)
`school` corridor | `classroom` | `bedroom` | `kitchen` | `mansion` red and gold hall | `street` city street | `rooftop` over the city | `forest` | `snow` | `ruins` old temple | `dungeon` long stone hall with a throne | `sky` flying island | `void` black mirror floor, only the hero and the power | `storm` | `dusk` | `night` | `square` town square with people | `graves` | `war` big army on hills. Sizes: top of `aura/places.py`.

**Objects:** `PROPS = [dict(prop="city/car_police", at=(4, 2, 0), yaw=20), ...]`, in a hand: `one("<name>", hold="weapon/katana")`.
- `python aura/packs.py`: about 420 ready-made models: `city/` cars, buildings, lamps | `graves/` crypt, coffin, dead trees | `dungeon/` pillars, banners, chests, torches | `forest/` trees, rocks | `weapon/` katana, zweinhander, spear, halberd, axe, shield
- `python aura/things.py`: aura things that glow in the hero's colour: portal, magic_circle, crystals, rocks_float, black_hole, red_moon, eclipse, sword_field, shrine_gate, light_sword, scythe, magic_staff, power_ball, throne, and about 130 everyday objects

**Example people** to learn from: Nox, Kiko, Bram, Drip, Rook, Tomas, the Iron King. The user's film has the user's own people.

## Effects

**On a person**, `pow=P(...)`, each 0-1: `rim` light on the edge | `eyes` | `flame` | `rise` sparks and stones | `ring` shock ring | `crack` burning ground | `beam` light up to the sky | `bolt` lightning | `sign` their own sign behind them (sun, wheel, bars or bear, from the card). All in their aura colour.
**In the world**, `aura=dict(...)`:

| where | what |
|---|---|
| everywhere | `dim` the world goes dark (always with a power) |
| storm, dusk, night | `sky` 0-1 the sky tears open, `lift` 0-1 army and stones float, `rain` 1 falls / 0 hangs in the air / 2 none |
| square | `sword` swords fall, `kneel` the knights kneel one by one, `eclipse` black sun, `shades` 0-40 shadow soldiers, `cheer`, `laugh` |
| graves | `hand` a hand comes out of the grave, `glow` the name shines |
| war | the hero's own army rises, burning chains, a hand with real fingers, `dust`, `embers`, `beams`, `stomp` = second when the army stamps |

**Pictures of light** in the world (`aura/packs.py`, page with all of them: `assets/packs/effects_sheet.jpg`): `fx/spark_05` lightning, `fx/slash_04` a cut, `fx/magic_02@floor` turning circle on the ground, `fx/twirl_03` swirl, `fx/star_09` burst, `fx/smoke_04`, `flip/explosion_01_8x8` moving explosion.
`dict(prop="fx/circle_02@floor", at=(0, 6, .1), show=(5, 5.6), grow=(.2, 4))` is a shock ring from second 5. Other colour: `fx/spark_05:#ff3030`. One or two at a time, short, **behind** the hero, never over the face.

**On the finished picture**, `AURA["fx"]`: ink, flash, shake, ring, speed, drain, beam, glint, dark (top of `aura/finish.py`).

**Order of the power moment:** tiny move close up -> music gone -> `ink` picture for 2-4 frames -> about 1 s nothing -> hit, each picture wider -> scared giant -> calm face.
Their story needs something that is not here? Build it: clothes and things in `characters/<name>_extra.py`, the rest next to `aura/power.py`. Show a picture of it first.

## Making a film

1. **Story.** Put their idea into the order above: title, lines, and what the viewer sees second by second. Show all of it. **Wait for a yes.**
2. **Film file** `aura/films/<name>.py`: `LINES`, `SHOTS` (format: top of `aura/film.py`) and `AURA` (words, music, sounds, effects). `aura/films/example.py` shows how a whole file is written. Take the format from it, not the story.
   `say=("<name>_talk", "<name>_calm")` moves the mouth exactly to the words.
3. **Voice** `python kit.py voice <name>`, then `python kit.py check <name>` until 0 problems.
4. **Pictures** `python kit.py pictures <name>`. Look at every one honestly: would I stop scrolling? Redo weak ones, then show the user. **Wait for a yes.**
5. **Small film** `python kit.py video <name> --small`. They watch and listen and say what bothers them.
6. **Full film** `python kit.py video <name>` in the background. Measure how long a picture takes before you name a time. If it stops, the same command goes on where it was.

One Blender at a time.

## Cameras

| shot | how |
|---|---|
| calm | front, chest high, fov 38, slow push |
| tiny | behind the hero, low, villain and army fill the rest; `focus` on the hero |
| boss | from low, fov 44, the villain's face fills the picture |
| detail | hand, eye, one raindrop; under 2 s |
| scale | 3-4 shots, each much wider, ends with the hero tiny under the sky |
| flip | same camera as boss, the villain is scared |

**Ready camera moves for everybody** (`aura/camera.py`, list with when to use them at the top): `import camera as C`, then in a shot `**C.push(k)`. The height fits by itself, for small people and giants.
calm: push pull hold slide tilt | big: low high top rise scale spiral | round: circle turn | fast: crash snap whip fly vertigo | together: over eyes two follow lead | hidden: peek.
Plan them like a film: a different move for every shot, calm ones for the hero, wild ones for the danger, `hold` right before the hit, `scale`, `rise` or `spiral` for the power.
`real="walk"` (also look close stand run car bike rocket) adds the shake of a real camera, `real=("run", .5)` half of it.

**Extra, only for the big army story:** `aura/moves.py` has 15 shots from the Nox film.

Low camera, few things in the picture, empty space. Every shot moves a little (`cam2`). Shots 1-4 s; slower before the power.
Sound: quiet before the hit, `boom` on it, then room to ring. You can't hear it: ask the user to listen.

## Sound, camera and voices

- **Sound:** `python kit.py sound <name>` makes voices, music and effects in stereo. The music is played on real recorded instruments and follows the story: `score=cues(start, threat, roar, quiet, hit, after, end)` (seconds). It is silent before the hit and biggest on it. Own music: `aura/films/<name>.mp3`, only music they may use.
- **Sound effects** `S("boom", second, loudness)`: boom, riser, suck, hum, tear, stomp, army, chain, heart, glint, step, thunder_short, thunder_long, stones, stone_slide, metal_heavy, punch, cloth ... Silence, then `heart`, then `boom` is the strongest trio.
- **A voice for everybody** in the card: `voice` with `free` (which voice), `speed` and `sound`: giant, hero, deep, plain, bright, old or small. For one line: `fx` roar, small (scared), soft, dark. Keep every line over +4 dB above the rest (it prints that).
  Own recordings or ElevenLabs: put `1.mp3`, `2.mp3` ... into `aura/films/<name>_voice/`.
- **Captions** come from the lines; ` | ` starts a new part.
- **Camera:** `path` = curved ride, `hand` = held by a person, `punch` = a hit, `roll`/`roll2` = tilting, `shake`. The villain gets wild cameras, the hero calm ones.
- Claude can't hear: say so and ask the user to listen.

## Fix this

Read the error, fix the cause, run the same step again, and say in one sentence what was wrong. Drawing stops mostly because of too little memory: ask them to close the browser and games, then run the same command again.
