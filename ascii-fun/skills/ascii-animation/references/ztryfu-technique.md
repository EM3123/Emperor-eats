# How ztryfu draws its ASCII (read from the shipped source)

Source: https://ztryfu.dev/en/ (game code in `assets/App-*.js`, `Stage3D-*.js`, `Stage-*.js`, `atlas-*.js`). Read from minified shipped code, not from the developer's own notes, so parameter names are exact but intent is inferred.

## The core idea
The screen is rendered normally, then a post-pass turns it into characters. "The screen becomes letters: the brightness of each cell picks the letter" (the code's own comment, translated). Figures and terrain are built from letters in 3D, and the post-pass finishes the look.

## 1. Glyph atlas (atlas module)
- Font: `700 50px "JetBrains Mono", ui-monospace, Menlo, monospace`, drawn on a canvas.
- Each candidate character is drawn into a 40x64 canvas and its **ink** is measured as the sum of the alpha channel.
- Characters are sorted by ink. For 32 levels, the code picks the character closest to each evenly spaced target from 0 to the maximum ink. Level 0 is always a space.
- The chosen 32 glyphs are drawn side by side into one 1280x64 texture (40 px per glyph), with mipmaps on.
- So the ramp is built from the font's real ink, not a hand-typed string.

## 2. Post-pass (Stage3D shader)
Per screen pixel, the shader works out which cell it is in:
- Cell size: `cellPx = (uCell * 0.625, uCell)`. The 0.625 width-to-height factor matches a monospace font's proportions.
- `uCell = 11 * p`, where `p` scales with resolution, so the cell size tracks the screen.
- `cell = floor(fragCoord / cellPx)`, `local = fract(fragCoord / cellPx)` (position inside the cell).
- The scene is sampled once at the cell centre, not per pixel.
- `lum = dot(src, (0.3, 0.59, 0.11))`, the standard perceptual weighting.
- **Glyph index:** `gi = floor(lum * 1.4 * (N - 1)) + floor(hash(cell + tick) * 3)`, clamped to `[1, N-1]`.
  - Brightness picks the level, scaled by 1.4 so bright areas reach the darkest glyphs.
  - Each cell adds a random 0 to 2 offset that changes with `tick`. This gives a shimmering, hand-typed texture instead of a rigid grid.
- The glyph's ink is read from the atlas at `local`, clamped to 0.03 to 0.97 so glyph edges don't bleed into neighbours.
- **Colour:** `(src * 0.9 + accent * 0.12) * ink + accent * ink * 0.04`. The letter takes the scene's colour, lightly tinted by an accent colour (a warm red by default in the code).
- The result is mixed into the frame by `uAscii`, so the effect can be faded in and out.

## 3. Letters in the 3D scene (Stage3D)
- Figures and terrain are made of letters placed on surfaces, not drawn as outlines.
- Which letters show is decided by an **ordered (Bayer) dither rank**, which keeps the pattern stable as the camera moves. There is a nested Bayer order on masonry-like courses so retained letters stay in rows.
- The rank changes over a range of camera angles (`smoothstep`), not at one angle, "so the letters round the outline do not all come and go together as the body turns". This is their fix for temporal flicker.
- A figure's silhouette letters are kept by an edge rule so the outline survives when the body is seen edge-on.
- Grass is drawn through a separate direct-grass path (`DIRECT_GRASS`), with per-blade data.

## 4. Other post effects in the same pass
Used sparingly, and each fades out after firing: a **flash** (brightness boost), **chromatic** colour fringing (channels sampled at slightly offset UVs), **glitch**, and expanding **rings**. These are event-driven effects, not always-on.

## What to take into our renderer
1. **Build the ramp from the font.** Measure each candidate's ink, sort, and pick 32 evenly spaced levels. Stop using a hand-typed ramp.
2. **Use a cell aspect of about 0.625.** Scale cell size from the screen, not a fixed pixel size.
3. **Sample once per cell at the centre.** Choose the glyph from that luminance.
4. **Add a small per-cell random offset that changes over time.** This is the shimmer. Keep it to a range of about 0 to 2 levels.
5. **Use an ordered dither for which glyphs show.** It keeps the pattern steady as things move.
6. **Spread any on/off change over a range.** Never switch a whole outline on one frame.
7. **Keep post effects rare and short-lived.** Flash, fringe and glitch are events, not a style.

## Gaps
- The full character set string (the `Yd` constant) was truncated in what I read; it starts with a space, `.`, `'` and a backslash. The exact set and order are not confirmed.
- Terrain and building layout (the Seoul setting) live in the scene modules, which I did not read in full.
- Animation timing and easing for characters live in `beats-*.js` and `state-*.js`, not read in detail.
