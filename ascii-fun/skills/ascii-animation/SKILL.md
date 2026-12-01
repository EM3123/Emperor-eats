---
name: ascii-animation
description: Make beautiful ASCII and text-mode animation with a calm, hand-made, Studio Ghibli-inspired feel. Use whenever the user wants ASCII art that moves, animated text art, a terminal or web animation made of characters, a short looping "moving art" clip for Instagram, Reels, TikTok or Shorts, or an ASCII hero, background or divider for a marketing or landing page. Also use it for density-ramp image-to-ASCII, parallax landscapes, wind through grass, falling leaves, or anything described as "ascii" plus "animation", "vid", "motion" or "moving". Covers the look, the motion craft, the rendering pipeline to MP4 and web, and a working reference renderer. Make sure to use this skill even if the user only says "make me something like those ASCII reels".
compatibility: Python 3 with Pillow (PIL). ffmpeg for MP4 output. Monospace font at /usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf (edit FONT_PATH in the script if it lives elsewhere).
---

# ASCII animation

This skill makes text-mode animation that looks hand-made and calm. It is built from three pieces: a mood, a set of motion rules borrowed from traditional animation, and a pipeline that turns a function of time into frames, an MP4 or a web preview. The reference script `scripts/render_scene.py` runs the whole pipeline, so start from it and change the scene rather than writing from scratch.

Work the way the user works: the goal is beautiful output, so look at the rendered frames before you call anything done. Reading the code tells you nothing about how it looks.

## 1. Pin the brief first

Ask only what you cannot infer. Settle these before coding:
- **Destination:** Instagram Reel or Short (1080x1920, 9:16), square post (1080x1080), web hero or divider (HTML, see section 6), or terminal.
- **Length and loop:** a 6 to 15 second loop works best for social. Decide whether the last frame should join the first.
- **Subject and mood:** what is the one thing the viewer sees? Name it in one sentence.
- **Motion budget:** how many things are allowed to move at once? Default to two: the wind and one character or object.

If the user gives a reference (a link, a description of a clip they love), describe what makes it work in your own words (pacing, colour, what moves) and check that reading with them. Do not copy a specific artist's characters, frames or signatures.

## 2. The mood (what "Ghibli-inspired" means here)

Ghibli-style scenes feel warm, unhurried and specific. Translate that into text art like this:
- **Stillness is part of the piece.** Most of the frame is still. Motion happens in a few places and the rest holds. A hold of one to two seconds lets the viewer read the image.
- **Wind is the connecting motion.** One wind wave travels across grass, leaves and cloud edges. Everything else responds to it, with a small delay. Wind makes a scene feel alive without making it busy.
- **Depth through parallax.** Far layers move slowest, near layers fastest. Three to four layers is enough. Faint, low-contrast far layers and dense, dark near layers sell distance.
- **Warm, limited palette.** Paper or cream ground, soft greens, one ochre light colour, one accent for a small object. Never more than five or six colours in one piece.
- **Light moves slowly.** Sunlight dapples drift across the ground by recolouring cells, not by moving characters.
- **Scale comes from one small figure or object.** A tiny figure walking a ridge tells the viewer how big the landscape is.

## 3. Motion craft (the rules that make it look right)

These come from traditional animation and the ASCII animation literature. Apply them to any scene:
- **Ease in and out.** Nothing should start or stop at full speed. Use a sine or smoothstep curve on any value that changes direction or speed. Linear motion looks mechanical.
- **One main action at a time.** Stage the scene so the eye knows where to go. If two things move at full strength, one of them is wrong.
- **Overlap and follow-through.** Leaves lag the wind by a fraction of a second. Grass blades lean later further from the source. Settling happens after the action, not with it.
- **Animate on twos for characters.** A hand-drawn figure changes its pose every two frames at 12 fps (six drawings a second). Hand-made art on ones looks like a slideshow.
- **Holds at the start and end.** The first and last second of a loop should be calm so the loop is easy to notice and easy to skip past.
- **Slow in, slow out for the whole piece.** Start and end the wind near rest. A piece that begins and ends in the same still image loops cleanly.
- **Spacing matters more than duration.** Check how far each element moves between frames, not just how long the clip runs. Wide spacing reads fast; close spacing reads slow.
- **Keep the moving parts small.** Animate a handful of cells well rather than the whole frame badly.

## 4. Drawing with characters

- **Density ramp:** map brightness to characters from light to dark: `" .:-=+*#%@"`. Test the ramp in the actual font, because glyph weight varies. Reverse it for light backgrounds.
- **Structure ramp for lines and figures:** use `/ \ | _ ( ) ' ~ ,` to draw outlines, grass and water. Do not fill outlines with dense characters.
- **Cell aspect:** monospace cells are about twice as tall as wide. Sample half as many rows as columns, or use 72x128 for a 9:16 frame.
- **Grain:** add a little hashed jitter to density (`hash2(x, y)`) so flat areas do not look like a tint. Keep it small or it becomes noise.
- **Colour per cell:** colour belongs to the layer, not the character. Give each layer one colour and vary only its density.
- **Background as gradient:** sky and haze are background colours painted per row, not characters. Characters are for things with edges.
- **Hand-made figures:** draw small figures (three or four lines) as a list of strings, two or three poses, and keep every pose the same width.
- **Clear silhouettes:** the outline of any character should read at a glance. If it does not read at phone size, make it bigger or simpler.

## 5. The pipeline

For the full step-by-step process, with the evidence and the tests for each step, read `references/process.md`. The engine that implements it is `scripts/ascii_engine.py`, and `scripts/test_ascii_engine.py` checks it (15 tests). The older `scripts/render_scene.py` is a landscape demo, not the image engine.

Every frame is a pure function of time `t`. That makes renders reproducible and lets you scrub to any moment.

1. Build a grid of `cols x rows` cells (each cell holds a character and a colour, plus a background colour per row).
2. Paint layers back to front: sky background, clouds, far ridge, mid ridge, near ground, leaves, grass band, figure, sunlight dapple.
3. Render each grid to a PNG at the target size, with the monospace font sized to fit the cell.
4. Encode the PNGs to MP4 with ffmpeg: H.264, `yuv420p`, 12 fps, `+faststart`.
5. Optionally write every frame as plain text, for a web preview or for an ASCII-only version.

Reference script: `scripts/render_scene.py`. Run it, then change the layer functions.

```bash
# quick check at phone-ish size, then look at a frame
python3 scripts/render_scene.py --out build/preview --seconds 4 --cols 60 --rows 80 --size 360x640

# full 12 s reel at 9:16 with MP4
python3 scripts/render_scene.py --out build/reel --seconds 12 --cols 72 --rows 128 \
    --size 1080x1920 --mp4 build/reel.mp4

# plain-text frames for the web version
python3 scripts/render_scene.py --out build/txt --seconds 4 --txt build/frames.txt
```

Always render a preview at small size first and look at a still frame with an image viewer before rendering the full clip.

## 6. Web (marketing pages and heroes)

- Put each frame in a `<pre>` with `font-family: ui-monospace, monospace`, `line-height: 1`, `white-space: pre`, and a background that matches the page.
- Drive frames with `requestAnimationFrame` at 12 fps (a fixed timestep), not with CSS keyframes, because most characters cannot be animated with CSS alone.
- Respect `prefers-reduced-motion`: show one still frame and offer a play button. This is an accessibility requirement, not an option.
- Pause when the element is off screen (`IntersectionObserver`) and when the tab is hidden.
- Keep the text version of the frames small. Only ship frames the page actually needs, or generate them in the browser from the same functions.
- At phone width, keep the `<pre>` inside a box with `overflow-x: auto` so the page itself never scrolls sideways.

## 7. Review before delivery

Check each item against rendered frames, not code:
- A still frame at 0 s, mid-clip and at the end. Does each one look good on its own?
- Only the intended things move. Nothing flickers from frame to frame. Grain is visible but not noisy.
- The figure, if there is one, reads at phone size.
- The loop seam is invisible, or the clip ends on a deliberate hold.
- The MP4 plays, is 9:16 (or the chosen ratio), and is under 60 seconds.
- On the web: reduced motion gives a still frame; the element pauses off screen.

If you cannot view the rendered frames yourself, say so and ask the user to look at them. Do not claim the piece is finished.

## 8. Common mistakes

- **Everything moving.** Pick one main action and let the rest hold.
- **Dense characters everywhere.** Use the ramp for tone and structure characters for edges. A solid block of `@` looks like noise.
- **Linear motion.** Wrap every moving value in an ease.
- **Random per frame.** Use `hash2` or sine functions of `t`. `random()` each frame looks like jitter.
- **Wrong aspect.** A square render of a 9:16 scene looks squashed. Check the cell aspect.
- **Too many colours.** Two or three layers in one hue family looks deliberate; a rainbow looks like a template.
- **Copying a specific artist.** Take the mood and the motion principles. Make the characters and the composition your own.
- **Shipping untested.** A piece that has never been viewed as an image is not finished.
