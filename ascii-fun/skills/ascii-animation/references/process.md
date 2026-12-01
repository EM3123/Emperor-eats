# The full process: image to ASCII, and ASCII to motion

This is the process as it is done by ASCII Magic (documented on its own site) and ztryfu (read from its shipped code), with the matching step in our engine, `scripts/ascii_engine.py`. Each step says what it does, why, and how we tested it.

## Part A: a still image (ASCII Magic "Characters")

**Step 1. Choose the source and crop tight.**
ASCII Magic: "Crop tight. ASCII has limited resolution, fill the frame with your subject." Start from high-contrast, recognisable subjects; busy or flat images turn to noise.
*Engine:* `render_frame` takes any image; cropping is the caller's job.

**Step 2. Build the ramp from the font, not by hand.**
ztryfu measures every candidate glyph's ink (sum of alpha) in its font, sorts them, and picks N levels at evenly spaced ink targets. Level 0 is a space.
ASCII Magic offers presets such as `@#S08Xx+=-;:,.`, and "Detailed" and "Minimal" ramps. Their ramps are typed strings, so they are not measured.
*Engine:* `build_atlas` does the ztryfu method with the 70-glyph set recovered from ztryfu (`RAMP_SET`). Test: 32 levels, level 0 is blank, ink is non-decreasing from 0 to 1.
*Choice:* measured ramps look more even on screen, because the glyph weights are accounted for.

**Step 3. Set the cell size and aspect.**
Monospace glyphs are about twice as tall as wide. ztryfu uses a cell about 0.6 wide to tall; ASCII Magic uses 0.625. ASCII Magic notes that smaller cells give more detail and a slower export.
*Engine:* `grid_for` picks rows so the output has the source's aspect. Test: output aspect within 3% of the source (measured 0.16%).

**Step 4. Average each cell.**
ASCII Magic: "measures the average brightness of each cell". ztryfu samples one point at the cell centre. Averaging is steadier, and it is what ASCII Magic documents, so the engine averages (`Image.BOX`).

**Step 5. Tone: luminance, contrast, gamma.**
Luminance uses the perceptual weights `0.299 R + 0.587 G + 0.114 B` (both sites). ASCII Magic has contrast, density and brightness sliders; ztryfu boosts luminance (`lum * 2.5`, then `pow 0.78`) before mapping.
*Engine:* `lv = clip((lum - 0.5) * contrast + 0.5) ** gamma`. Test: the chosen glyph's ink correlates with the cell's brightness at r = 0.995 on the real photo.

**Step 6. Map brightness to a level, with dither.**
- `none`: round to the nearest level. Clean, but flat areas can band.
- `bayer`: add a fixed 4x4 ordered threshold before rounding. Static, so it never shimmers. ASCII Magic's dither guide recommends ordered dither for animation for this reason.
- `hash`: add random jitter that changes each frame. This gives ztryfu-style shimmer.
*Engine:* `render_frame(dither=...)`. Tests: bayer frames are identical (max diff 0); hash changes 6.1% of pixels between frames.

**Step 7. Edges (optional).**
Blur, then Sobel gradient. Where a cell's edge strength passes a threshold, replace its glyph with a directional one: `_` for horizontal, `|` for vertical, `/` and `\` for diagonals. ASCII Magic's "Edge emphasis" slider and the research notes describe this; ztryfu uses a similar edge rule for figures.
*Engine:* `edges=True, edge_threshold=...`. Test: edge cells yield `/ \ | _`. Observed: on the cloud photo, 0.25 is busy and 0.35 is calmer; expect to tune this per image.

**Step 8. Colour (optional).**
Mono on a dark background is the classic look. Colour takes each cell's mean colour, with chroma kept and brightness set by the level (ztryfu: `hue * (0.14 + 1.1 * lv)`).
*Engine:* `color=True`. Test: same output size.

**Step 9. Export.**
ASCII Magic exports PNG, JPG, GIF and MP4, at 1x to 4x. H.264 needs even dimensions.
*Engine:* the output is trimmed to even width and height. Test: output size is even.

## Part B: motion

**Step 10. Frames are a function of time.**
Every frame is a function of `t`, so the render is reproducible. ASCII Magic renders per frame; a 24 fps clip is common in its guides.
*Engine:* `render_frame(frame=i)` plus `reveal=t`.

**Step 11. Shimmer on purpose, not by accident.**
Random per-frame changes read as jitter. ztryfu uses a per-cell random offset that changes at about 11 Hz, and more of it at edges. Use `hash` for texture and `bayer` where things must stay still.

**Step 12. Transitions: nearest first.**
ztryfu's comment: "the nearest things become letters first." Cells are revealed by distance from an origin; the rest stay as flat colour blocks until the sweep reaches them.
*Engine:* `reveal_mask` and `render_frame(reveal=..., origin=...)`. Tests: the revealed count goes 0 to all, monotonically; the sweep starts from the origin. Visual check: the mid-sweep frame shows letters at the centre and blocks outside.

**Step 13. Motion trails (ztryfu).**
Cells that a moving figure has left turn into letters over time (a trail texture decays). Not implemented yet in the engine.

**Step 14. Post effects, rare and brief.**
ztryfu: flash, chromatic fringe, glitch and rings, each fading out. ASCII Magic: scanlines, bloom, CRT curve, film grain, RGB split, each with an intensity slider. Use one or two, and use them as events, not a default.
*Engine:* not implemented. Add later, and test each one visually.

**Step 15. Encode.**
`ffmpeg -framerate 12 -i frame_%03d.png -c:v libx264 -pix_fmt yuv420p`. Check frame count and dimensions with `ffprobe`.
*Tested:* 24 frames at 1000x526, playable MP4.

## What the tests cover, and what they don't

Covered by `test_ascii_engine.py` (15 checks): ramp construction, level order, aspect, tone correlation, dither stability, shimmer, edge glyphs, colour size, even output size, sweep monotonicity and origin.

Not covered: whether the result looks good. Every number above can pass while the picture is wrong. Look at the frames yourself, with the Read tool on the PNG, before calling a piece finished. The mid-sweep frame and the cloud photo were checked this way; the motion feel has not been judged by eye at full speed.

## Where the two sites differ

| Step | ASCII Magic | ztryfu | Engine |
|---|---|---|---|
| Ramp | typed presets, or custom | measured from font ink | measured |
| Cell sample | average | centre point | average |
| Aspect | 0.625 | 0.6 | 0.6 (set by cell size) |
| Dither | 15 algorithms (Bayer, Floyd-Steinberg, etc.) | ordered Bayer rank for letters, hash shimmer | bayer and hash |
| Transition | effects stack | nearest-first sweep | nearest-first sweep |
| Motion trail | not documented | yes | no |
| Edges | edge-emphasis slider | edge rule for figures | Sobel to directional glyphs |
