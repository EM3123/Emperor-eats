# ASCII art and ASCII animation: research notes

Compiled from web search and page reads. Items marked **(unverified)** came from search snippets only, or from pages that could not be read.

## 1. Image-to-ASCII methods

**Tone-based (density ramp).** Map each cell's luminance to a character from a light-to-dark ramp. Simple, works on photos and video, and needs many columns to look good. Rank glyphs by their measured ink coverage in the actual font so brightness maps perceptually (a technique reported by a tool-maker; **unverified** against code).

**Structure-based.** Choose characters for the shape of the line in each cell, so edges are traced with `/ \ | _` rather than shaded. Fewer cells, more hand-like. Source: Xu, Zhang and Wong, "Structure-based ASCII art", ACM Transactions on Graphics 29(4), SIGGRAPH 2010. The paper uses an alignment-insensitive shape similarity metric to match character shapes to the image's major lines ([SIGGRAPH History](https://history.siggraph.org/learning/structure-based-ascii-art-by-xu-zhang-and-wong/), [ACM DL](https://dl.acm.org/doi/pdf/10.1145/1778765.1778789)). **Full paper not read.**

**Edge pipeline (common in practice).**
1. Difference of Gaussians (DoG) to suppress flat areas and emphasise edges. Common kernel ratio about 4:1 or 5:1 ([Wikipedia: Difference of Gaussians](https://en.wikipedia.org/wiki/Difference_of_Gaussians)).
2. Sobel filter on the DoG output for gradient magnitude and angle.
3. Quantise the angle to four bins, each drawn with `/`, `\`, `|` or `_`.
4. Use the tone ramp for cells with no strong edge.

One project reports DoG edges look noticeably better than plain Sobel edges ([webcam-to-ascii](https://github.com/bhoot1234567890/webcam-to-ascii)). **Parameter values unverified.**

**Shape matching.** Compare each image cell to rendered glyphs with a mismatch score that grows with pixel difference and with orientation difference. A 2022 paper adds a greedy placement step suited to proportional fonts ([Chung 2022, PDF](https://gwern.net/doc/design/typography/2022-chung.pdf)).

**Caveats.**
- Edge detectors are sensitive to contrast and scale.
- Downscaling loses thin features; DoG pre-processing helps keep them.
- Shape matching costs more than tone mapping.

## 2. ASCII video and animation

**ASCII-Shaders (pre-render to video).** A port of Acerola FX's ASCII shader ideas, pre-rendering video as ASCII animation ([GitHub: demelere/ASCII-Shaders](https://github.com/demelere/ASCII-Shaders)). Findings from the README:
- 8x8 pixel cells, chosen as the smallest size that stays legible.
- Downscale by the cell size, then upscale, so each pixel matches one cell.
- Luminance quantised to about 10 levels; near-black maps to a space.
- Sobel angle quantised to four directions, built into 8x8-tile histograms with a minimum-edge threshold.
- Monochrome base. Its author notes high contrast "causes eye fatigue pretty quickly", so lower-contrast colour pairs are suggested.
- Close-up works best. Zoomed out, "everything jumbles together" and faces become unreadable.
- Pipeline: extract frames at 30 fps, apply the shader per frame, re-encode with ffmpeg (H.264, yuv420p).

**Frame-rate and timing practice.**
- Match the source frame rate where practical; lower the FPS or width if the terminal struggles ([RipperdocNiladri/ASCII-Art](https://github.com/RipperdocNiladri/ASCII-Art)).
- Frame rate is a per-clip choice, not a fixed setting ([fossage/ASCII-Video](https://github.com/fossage/ASCII-Video)).
- Pre-converted frames stored as text avoid re-running conversion at playback ([LabEx tutorial](https://labex.io/tutorials/python-ascii-art-animation-with-opencv-298850)).
- Smoothing reduces shimmer but does not fix frame-rate judder ([RipperdocNiladri/ASCII-Art](https://github.com/RipperdocNiladri/ASCII-Art)).
- One Ghostty-based animation was rendered at 24 fps, resampled with ffmpeg's fps filter ([pierce.dev](https://pierce.dev/notes/making-an-ascii-animation)).

**Temporal coherence.** Searches found little on ASCII-specific temporal coherence. The practical measures are temporal blending, limits on frame skipping and timing locked to the source. A general video-model paper defines coherence as strong correlation between each frame and the next ([arXiv 2102.04533](https://arxiv.org/pdf/2102.04533)). This is the closest reference found, and it is not about ASCII.

**Donut (torus) as a classic.** The spinning ASCII donut renders a torus with a z-buffer and a luminance ramp. The canonical explanation is Andy Sloane's "Donut math: how donut.c works" (a1k0n), which I could not read from this sandbox. Summary from secondary sources: a point is drawn only if it is nearer than what the z-buffer already holds; storing 1/z lets the buffer start at 0 for infinite depth; luminance comes from the surface normal dotted with a fixed light direction, and negative luminance faces away and is skipped ([SmartCLI notes](https://github.com/dwgx/SmartCLI/blob/main/knowledge/works/donut-c.md)). **Primary source unread.**

## 3. Hand-made ASCII art

**Joan G. Stark ("jgs", "Spunk").** Among the best-known ASCII artists of the 1990s and 2000s. Her work appeared largely on Usenet (alt.ascii.art) from 1996 to 2003. Her process was slow and selective: about 15 to 20 minutes per piece, with many attempts discarded for clean line work. She drew in Courier and FixedSys-style fonts ([ASCII Art Archive](https://www.asciiart.eu/history-of-ascii-art), [Wikipedia: Joan Stark](https://en.wikipedia.org/wiki/Joan_Stark), [GeoCities mirror](https://geocitiesmemory.com/5/joan-stark)). **Detailed technique not found; these are secondary accounts.**

A free monospaced tribute font, Jgs Font, was released in 2023 by Adel Faure ([Velvetyne](https://velvetyne.fr/news/about-ascii-art-and-jgs-font/)).

## 4. Practical rules drawn from the research

- **Cell size:** about 8x8 pixels is a common legibility floor for pixel-to-cell conversion (ASCII-Shaders).
- **Edges before tone:** DoG then Sobel, then quantised directional glyphs, then the tone ramp for everything else.
- **Limit the colour:** monochrome or two colours. High contrast tires the eye.
- **Close framing:** ASCII reads best when the subject fills the frame.
- **Frame rate:** 12 fps for a deliberate retro feel, 24 to 30 fps for smooth video, always matched to the source where possible.
- **Pre-render:** store converted frames rather than converting at playback.

## 5. Gaps

- Full text of Xu, Zhang and Wong (2010) not read.
- a1k0n donut write-up not read (host blocked from the sandbox).
- No primary source found for Joan Stark's step-by-step technique.
- Temporal coherence for ASCII video is under-documented; the approaches above are practice, not measured results.
