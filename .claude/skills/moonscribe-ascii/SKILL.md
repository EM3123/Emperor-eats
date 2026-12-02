---
name: moonscribe-ascii
description: Build high-density, multi-grid 2.5D/3D dark-fantasy ASCII engines, shaders, environments, and ARPG/MMORPG interfaces inspired by Senje's Moonscribe. Use when creating ASCII Canvas/WebGL renderers, normal-mapped glyph lighting, wind-reactive grass/hair, isometric water reflections, dynamic weather, procedural-to-manual map pipelines, or dark-terminal ARPG UIs (tree-shaped skill graphs, crafting previews, scroll-seal skill sockets, trading, and HUDs).
---

# Moonscribe High-Density ASCII Engine and UI Skill

Replicate a modern, atmospheric 2.5D/3D dark-fantasy ASCII aesthetic. This style is **not** classic one-character-per-tile terminal roguelike art. It is a multi-layered, normal-mapped, GPU-friendly glyph rendering system, paired with crisp Path of Exile-inspired monospace UI.

Inspired by the visual language of Senje's Moonscribe devlog reels. Do not copy Senje's art, names, or assets. Build original work in this style.

---

## 1. Core Visual Philosophy

1. **Heterogeneous multi-grid rendering (no global terminal grid).** Never lock the whole viewport to one uniform monospace matrix. Each material layer owns its own grid density, cell scale, orientation, and animation rule.
2. **Darkness does 70% of the work.** Keep scenes submerged in obsidian shadow (`#05070a`). Form, terrain, and depth emerge from localized point lights, moonlight, rim highlights, and selective emissive bloom.
3. **Isometric 2.5D spatial depth.** Enforce isometric projection cues on every layer: elevated high ground looking down onto lower geometry, parallax-shifted sky, clouds, and moon, fake grounded shadows under characters, and vertically compressed water ripples.
4. **Destructibility by construction.** Props and structures are discrete assemblies of positioned glyph cells. When destroyed, they shatter into physics-driven ASCII debris made from the same glyphs that built them.

---

## 2. Color Tokens and Emissive Rules

Use desaturated dark-fantasy environment tones so small emissive focal points pop:

```css
:root {
  /* Void and environment base */
  --void-black: #05070a;
  --obsidian-panel: rgba(8, 11, 16, 0.88);
  --pine-shadow: #0f2419;
  --grass-mid: #284b2a;
  --wet-slate: #2b3640;
  --stone-lit: #8ea0b0;
  --submerged-teal: #0d3b46;
  --river-deep: #081826;
  --cloak-crimson: #6e1b24;

  /* Selective emissive accents (additive bloom only here) */
  --torch-amber: #ff8c32;
  --ember-gold: #ffd166;
  --ui-cyan: #38e8ff;
  --moon-white: #e6f1ff;
  --danger-eye: #ff3b3b;

  /* UI borders and text */
  --border-hairline: rgba(255, 255, 255, 0.16);
  --text-primary: #d8e2ec;
  --text-muted: #6c7a89;
}
```

- Apply glow or bloom **only** to high-luminance emissive passes: torches, ember halos, hostile eyes, active cyan skill paths, lightning, and aura rings. Never wash the whole screen in bloom.
- Avoid saturated matrix green. The palette is amber, cyan, and white over near-black, not hacker-terminal green.

---

## 3. Per-Material Glyph Vocabularies and Surface Behaviors

Select glyphs by both **material structure** and **per-cell light intensity**.

### A. Stone, ruins, and sculpted props (normal-mapped)
- **Grid:** rigid local grid aligned to the asset surface.
- **Luminance ramp (brightest to darkest):**
  ```text
  Bright:  @ # W M N B 8 Q 0 $ & %
  Mid:     D d b p q w u s r c z x o
  Dark:    / \ | ( ) + ~ : ; , . `
  ```
- **Composite assets:** layer two behaviors on one prop, such as static stone masonry with a separate wind-reactive moss layer on the top edges.

### B. Grass, foliage, and character hair (micro-vector fields)
- **Grass:** never render grass as horizontal text rows. Scatter dense micro-strokes (`/`, `\`, `|`, `,`, `'`) with occasional flower or dew accents (`*`, `.`), driven by a continuous 2D noise wind field. Design for instanced scale: hundreds of thousands to millions of blades per zone.
- **Tree canopies (for example cypress):** use a custom canopy grid and a dense organic symbol cluster, so foliage reads as layered 3D crowns, not flat stamps.
- **Character hair:** reuse the grass shader with a shorter stroke length, a head-anchor constraint, and velocity lag.

### C. Armor, chainmail, and enemies
- **Chainmail and metal:** tight specular glyph clusters (`o`, `*`, `8`, `Q`, `B`), layer-blended over the terrain tile beneath, with brightness shifting across curved shoulder and torso normals.
- **Enemies:** adjust grid resolution and glyph sharpness per archetype. Use stark, high-contrast bone glyphs for skeletons, and dense, jagged organic grids for large monsters and multi-tile bosses.

### D. Water, waterfalls, and submerged areas
- **River surface:** directional flow scrolling plus an inverted reflection pass: faked sky, drifting cloud reflections, a parallax-adjusted moon, and mirrored shoreline foliage in navy, cyan, and white.
- **Isometric ripples:** always compress ripple ellipses vertically (`scaleY` about 0.45 to 0.55), so they lie flat on the isometric plane. Never draw perfect circles.
- **Waterfalls:** stack downward-streaming glyph columns over dark cliff masonry, topped by soft alpha-blended white mist at the plunge pool.
- **Flooded dungeons:** render submerged stairs and architecture under a semi-transparent teal or navy waterline overlay, with contrast attenuated by depth.

### E. Dynamic weather and atmosphere
- **Rain** combines three elements:
  1. Diagonal falling streaks across the camera plane.
  2. **Brief surface-impact splash glyphs** that pop stochastically on stone, roofs, grass, and water. These ground the rain in the world.
  3. Periodic full-screen white lightning flashes that briefly lift ambient light across dark canopies, then decay exponentially.
- **Clouds and high ground:** soft drifting cloud shadows across lower terrain, and cloud reflections on water.

---

## 4. 2D Normal-Mapped Lighting, Shadows, and Fog

Never light ASCII sprites flatly. Attach a normal map (or a procedural surface normal) to every sculpted asset and tile:

```glsl
// Per-glyph lighting drives both glyph index and RGB/alpha intensity
vec3 N = normalize(texture(uNormalMap, vUv).rgb * 2.0 - 1.0);
vec3 L_vec = uLightPos - vWorldPos;
float dist = length(L_vec);
float atten = 1.0 / (1.0 + uLinear * dist + uQuad * dist * dist);
float ndotl = max(dot(N, normalize(L_vec)), 0.0);

float lum = clamp(uAmbient + ndotl * atten * uLightIntensity + uLightningFlash, 0.0, 1.0);
int glyphIdx = int(floor(lum * float(uRampLength - 1)));
vec3 finalColor = mix(uShadowTint, uMaterialColor, lum) * (0.25 + 0.75 * lum);
```

- **Fake character shadow:** a soft dark oval directly beneath each entity, so characters stay anchored over dense grass and stone.
- **Fog of war and cursor view:** radial line-of-sight lighting, plus a subtle cursor-directed inspection cone.
- **Darkness telegraphing:** for threats hidden in fog or at water's edge, show **glowing eyes** at full emissive brightness before revealing the glyph body.

---

## 5. ARPG and MMORPG UI and Systems

All UI overlays share the terminal-fantasy look: **no rounded SaaS cards, no drop shadows, no glossy gradients.**

### A. Global UI grammar
- **Panels:** `#05070a` or `rgba(8,11,16,0.88)` fill, `1px solid rgba(255,255,255,0.16)` border, border radius 0 to 2px.
- **Typography:** crisp monospace (JetBrains Mono, IBM Plex Mono, or Fira Code), with generous tracking on headers such as `CRAFT - Look`.
- **Controls:** ASCII-bracketed slots and actions (`[1]`, `[LMB]`, `[EQUIP]`). Hover and active states shift the border or glyph to `--ui-cyan` or `--torch-amber`.

### B. Literal tree-shaped passive skill graph
- Arrange passive nodes as an **organic branching tree** (roots, trunk, boughs, outer canopy), joined by hairline branches over pitch black.
- Unallocated paths stay dim slate. Allocated branches glow `--ui-cyan`.
- Hover tooltips show Keystone trade-offs and path cost:
  ```text
  HAIL OF ARROWS [Keystone]
  +4 Projectiles
  30% less Damage
  ------------------------
  LMB - Take this path (44 points)
  ```

### C. Character gear, materials, and runes (`CRAFT - Look`)
- **8 equipment slots:** Weapon, Helm, Shoulders, Chest, Gloves, Legs, Boots, Look.
- **11 material tiers**, each visibly changing the preview's glyph sheen and palette: Iron, Steel, Bronze, Silver, Gold, Moonsteel, Nightglass, Bloodiron, Ossite, Emberstone, Dragonscale.
- **Rune and enchant sockets:** drag or click glyph runes (`+`, `^`, `*`, `z`, `/`, `x`, `v`, `S`) into weapon or armor sockets.
- **Live central preview:** render the equipped 2.5D ASCII character in real time, showing material sheen, cloaks, and emissive halos.

### D. Active and support skills (scrolls with symbol seals)
- Represent active and support skills as **scrolls inscribed with ASCII symbol seals** that link to modify behavior, rather than coloured gem sockets.
- Support mechanics: pulsing aura rings (Righteous Fire style), damage-over-time glyph ticks, minion summon and detonation (for example a Bone Explosion blast scaled to max HP), ascendancy branches, and boss phases that speed up casts and attacks.

### E. HUD and trading
- **Bottom HUD:** compact dark bar with level and XP (`LV 15 - 2047 / 4995 XP`), bracketed skill hotbar, and minimal HP and resource indicators.
- **Trading window:** symmetric two-pane hairline modal, with ASCII item cards, material tiers, rune seals, and explicit lock and confirm states.

---

## 6. Map and World Pipeline

Build zones in two stages:
1. **Sketch-to-procedural pass:** ingest a coarse colour-coded sketch (elevation, river paths, roads, village footprints, forest density) and procedurally fill terrain grids, tree clusters, and grass fields.
2. **Manual polish pass:** layer handcrafted landmarks on top of the procedural base: high-ground towers, flooded temple stair entrances, boss arenas, and torch anchors.

---

## 7. Web Implementation and Performance

Choose the rendering architecture by entity count and interaction:

| Target use case | Recommended stack |
|---|---|
| Full world, grass, normal maps, water (60 FPS) | WebGL2 (or Three.js with a custom `ShaderMaterial`), instanced quads sampling a crisp monospace **glyph texture atlas** |
| Tens of thousands of wind-animated grass glyphs | Instanced GPU draw with the wind field in a vertex shader. Do not create one DOM node per glyph. |
| UI, skill tree, and menus | React or plain HTML, Tailwind or hand CSS, with a Canvas overlay for line work (tree branches, constellations) |
| Static or lightly animated pages | Monospace text, `<pre>` art, and CSS keyframes. Use `prefers-reduced-motion` to stop animation. |

Rules of thumb:
- Build the glyph atlas once, at the device pixel ratio, and reuse it.
- Keep draw calls to a handful per layer. Batch by material.
- Separate the lighting pass from the glyph pass, so light moves without rebuilding geometry.
- Test at 60 FPS on a mid-range laptop before adding more layers.

---

## 8. Never Do (Anti-Patterns)

Include these rules when generating anything in this style:

- **No Matrix green rain** and no neon hacker-terminal look.
- **No uniform giant-font roguelike grids** where the characters look blocky and disconnected.
- **No flat, unlit colour.** Every foreground asset needs depth falloff, shadow gradients, or directional light.
- **No cluttered bright backgrounds.** Darkness and negative space do most of the atmospheric work.
- **No rounded pill buttons, drop shadows, or glossy gradients** on UI panels.
- **No copying** Senje's art, logos, names, or assets. Use the technique, not the artwork.
- **No bloom on everything.** Bloom belongs only on emissive glyphs.
- **No single global grid** for the whole scene when a material needs its own density.

---

## 9. Reference Shaders

`references/shaders.glsl` holds a WebGL2 (GLSL ES 3.00) reference for the pipeline above. It covers:
- the atlas contract: a 16 x 8 glyph atlas, NEAREST sampling, and the row layout for each material
- shared helpers: hash and value noise, fbm, glyph lookup, cloud shadows, and fog-of-war visibility
- pass 1: instanced normal-mapped glyph engine, with point lights, chainmail specular, and emissive bypass of fog
- pass 2: wind-bent grass and hair, with trample and velocity drag
- pass 3: water with reflection, moon parallax, isometric oval ripples, and submerged tint
- pass 4: diagonal rain, splash glyphs, selective bloom from the emissive buffer, and filmic rolloff

Read the file before writing a renderer. Treat it as a starting point. It has not been compiled or run in this repo, so check it in a real WebGL2 context before relying on it.

---

## 10. Checklist Before Shipping

- [ ] Each material uses its own glyph vocabulary and grid density.
- [ ] Lighting varies per cell (no flat colour anywhere).
- [ ] Bloom is confined to emissive passes.
- [ ] Palette tokens come from section 2, and the background is near-black.
- [ ] Panels use 1px hairline borders and bracketed controls.
- [ ] Animation respects `prefers-reduced-motion`.
- [ ] The page works at phone width with no horizontal scroll.
