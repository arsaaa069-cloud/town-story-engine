# Town Story Engine — Permanent Production Rules

> **Golden Checkpoint:** Git tag `v1.0-cast-locked`
> **Single Source of Truth Preset:** [`presets/cast_style_v1_locked.json`](presets/cast_style_v1_locked.json)

---

## LOCKED — DO NOT MODIFY WITHOUT EXPLICIT USER APPROVAL

The approved look from **Gate 1** (`bedroom`, `hallway`, `kitchen`, `girl_apron`) and **Gate 2** (both characters + all 12 emotions) is **permanently frozen**.

Never alter any of the following unless the user explicitly asks to change that specific item:

1. **Hair & Head Bone Lock (`hero_hair.glb`, `girl_hair.glb`):**
   - Do **NOT** change `offset_x`, `offset_y`, `offset_z`, `rot_z_deg`, `scale`, `width_mult`, `scale_mode`, or `auto_orient` in `presets/cast_style_v1_locked.json`.
   - Do **NOT** remove or alter `girl`'s head dome tuck (`0.07`) or gentle viewer-left bang lift (`+0.022m Z / -0.020m X`).
   - Hair must **always** remain rigidly parented to `BONE` **`Head`** with `[HAIR_PARENT:*] == PASS` (`max_drift_pm30 == 0.000000m`).
   - Hair shadow casting must stay disabled (`visible_shadow = False` + `Light Path → Is Shadow Ray` → `Transparent BSDF`) so cheeks/nose never get grainy shadow noise.

2. **Character Proportions & `girl_apron`:**
   - Do **NOT** change `hero` (`1.56m`, `body_sx=1.0`, classic R6 517-vert head & hoodie).
   - Do **NOT** change `girl` (`1.33m`, `body_sx=0.91`, `arm_extra_sx=0.81`, `arm_sy=0.84` flush shoulders, sculpted Woman R15-style head).
   - Do **NOT** change `girl_apron` (continuous cream bib tucked cleanly underneath the waist belt, shoulder straps, back bow, skirt, front pocket, `+5.5mm` offset, rigidly parented to `Torso`).

3. **Faces & 12 Emotions (`hero_face.png`, `girl_face.png`, `faces_gen.py`):**
   - Never replace the user's custom transparent PNGs with procedural drawn eyes.
   - Do **NOT** change `FACE_UV_TUNING` (`hero: zoom=1.28, shift_down=0.05`, `girl: zoom=1.28, shift_down=-0.035`).
   - All emotion variants (`neutral`, `happy`, `shock`, `smug`, `sad`, `blush`, `blink`, `talk`) must be built on top of the custom PNGs using **pure `alpha = 0` erasure** (zero beige/skin-color paint patches).
   - Native eyebrows (including hero's double-slit notch) must **always** stay preserved on `happy`, `blink`, and `smug`.
   - Never re-add 3D tear spheres or 3D eye highlight ovals under the eyes.
   - Keep `happy` smiling eye arcs leveled at a single shared horizontal `Y` (`hero_arc_t=0.54`, `girl_arc_t=0.67`).

4. **Lighting, Color & Cozy Room Backdrops:**
   - Stay strictly on **Blender 4.2 API (`BLENDER_EEVEE_NEXT`)** — zero `eevee.use_bloom`, zero `material.blend_method` / `material.shadow_method`.
   - Keep `AgX - Punchy` (fallback `AgX - Medium High Contrast`), `exposure = 0.06`, `Saturation = 1.20`, `Value = 1.00`, soft warm `FOG_GLOW` (`threshold = 1.05`, `mix = -0.55`).
   - Never revert rooms back to dark/empty walls, crushed black floors, or unlit grey table slabs.
   - Keep bright honey-oak floors, textured walls (`ep01_v2/room_textures.py`), and `HallDecorRoot` azimuth alignment in `hallway`.
   - Keep `use_shadow = False` on minor accent lights for fast EEVEE Next renders.

5. **Reuse Across All Future Episodes (`ep02`, `ep03`, ...):**
   - Every new episode **MUST** load character proportions, hair locks, face UV tuning, apron, render/color, and lighting directly from [`presets/cast_style_v1_locked.json`](presets/cast_style_v1_locked.json).
   - Never rebuild the R6/Woman character rig or re-tune hair/faces from scratch for a new episode.

---

## Mandatory Pre-Render Checklist (Before Any Full Episode Render)

- [ ] Both characters' feet rest flush on the floor (`Z = 0.00`).
- [ ] `[HAIR_PARENT:hero] ... (PASS)` and `[HAIR_PARENT:girl] ... (PASS)` (`max_drift_pm30 == 0.000000m`).
- [ ] `girl_apron` renders as one continuous piece (no pink gap between bib and waist belt, hair curls stay outside fabric).
- [ ] Generate and visually inspect the **storyboard contact sheet (`storyboard_sheet.png` / `gate3_sheet.png`)** before launching the full episode render (`Gate 4`).
- [ ] Never run Blender, FFmpeg video renders, or heavy ML installs locally — run only lightweight checks (`py_compile`, AST, Pillow tests) locally and execute renders in Google Colab GPU.
- [ ] Never advance to the next gate without explicit user approval.
