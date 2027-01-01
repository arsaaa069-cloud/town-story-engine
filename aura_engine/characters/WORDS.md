# Character cards

One person = one small file `characters/<name>.json`. Claude writes it from what the user says. Then `python kit.py character <name>` makes the person and draws them from all sides.

**Start from `kai.json` (hero) or `morrow.json` (villain).** Everything you leave out gets a simple default. A wrong word is reported in plain English together with the right ones.

| in the card | what it does |
|---|---|
| `name` | one small word, no spaces. Not one of the example people (nox, king, drip, kiko, bram, rook, tomas) |
| `about`, `secret` | the user's own words: who it is, and what the hero is hiding. Nothing is built from them, but the story needs them |
| `role` | `hero` or `villain` |
| `size`, `build` | a person 1.0, a big one 1.5, a giant 3.6 (a villain without a size becomes a giant); `slim`, `normal`, `wide` |
| `skin` | a colour |
| `hair` | `style` (picture: `assets/hair_sheet.jpg`), `color`, `tips` (colour of the ends). Without `color` it keeps its own. Real Roblox hairs: `afro`, `anime_bob`, `big_buns`, `braids`, `buzz`, `center_part`, `choppy`, `elf_hat`, `fluffy_buns`, `fringe`, `long_beard`, `long_curls`, `long_silver`, `long_straight`, `long_tied`, `messy_anime`, `messy_short`, `pigtails`, `short_curls`, `short_swept`, `space_buns`, `straight_bob`, `surfer`, `tied_locks`, `wavy_short` |
| `face.eyes` | `sharp` (cool), `sleepy` (calm, soft), `light` (only burning eyes in the dark, for monsters). Also `iris`, `brows` |
| `head` | a list: `hood`, `headphones`, `horns`, `antlers`, `ram_horns`, `small_horns`, `crown`, `circlet`, `halo`, `helmet`, `half_mask`, `blindfold`, `eyepatch`, `earring`, `cap`, `beanie`, `wide_hat`, `round_glasses`, `shades` |
| `top.type` | `long_coat`, `jacket`, `hoodie`, `cloak`, `robe`, `armour`, `suit` |
| `top.material` | `cloth`, `leather`, `shiny`, `rubber`, `knit`, `iron`, `gold`, `bone`, `fur`; also `color`, `inside` (lining), `trim` (edges), `shirt` |
| `arms` | `sleeves`: `long`, `short`, `rolled`, `wide`, `armour`; `gloves`: `none`, `leather`, `bandages`, `iron`, `claws`, `wool`; `gloves_color` |
| `legs` | `type`: `pants`, `baggy`, `armour`, `robe`; `boots`: `boots`, `sneakers`, `iron`, `sandals`; `color`, `boots_color` |
| `extras` | a list, each with its own colour if you like (`"cape:#6d1030"`): `scarf`, `cape`, `torn_cape`, `fur_collar`, `shoulder_plate`, `shoulder_plates`, `spikes`, `belt`, `strap`, `chains`, `sword_back`, `staff_back`, `wings`, `bandages`, `long_tails` |
| `emblem` | a sign of light on the back: `sun`, `moon`, `star`, `flame`, `bolt`, `eye`, `diamond`, `cross` |
| `aura` | `color`, `light` (the bright middle), `sign` (what appears behind them): `sun`, `wheel`, `bars`, `bear`, `none` |
| `voice` | `sound`: `giant`, `hero`, `deep`, `plain`, `bright`, `old`, `small`; `free`: a Kokoro voice (men: `am_fenrir`, `am_onyx`, `am_michael`, `am_puck`, `am_eric`, `bm_george`, `bm_fable`; women: `af_heart`, `af_bella`, `af_nicole`); `speed` about 0.9 to 1.1 |

Colours are written like `#1f8a70`.

**Something no word can say** (a broken wing, a lantern, a robot arm): write `characters/<name>_extra.py` with `def head(k, c)`, `torso(k, c)`, `arm(k, c, side)` or `leg(k, c, side)`. The shapes are in `aura/people.py` and `aura/wear.py`.

**Faces everybody has:** calm, talk, side, bored, smirk, grin, look, sad, scared, angry, shout, closed, power, power_talk, power_smirk, beg, proud, afraid, afraid_talk. In a film: `<name>_calm`. People with `sharp` or `sleepy` eyes also have firm, soft and shocked.

**In a film:** `one("kai")`, `one("morrow", face="morrow_shout")`.

## What makes a strong pair
- The hero has **one strong colour** and a calm face. One strange thing about them that people want to understand.
- The villain is the opposite: other colour, huge, loud, heavy.
- Dark clothes need a bright edge (`trim`) or a light world, or they vanish at night.
- Own characters only. Never rebuild Renn, Nox or somebody else's hero.
