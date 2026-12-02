// ============================================================================
// MOONSCRIBE HIGH-DENSITY ASCII RENDERING SHADERS (WebGL2 / GLSL ES 3.00)
// File: .claude/skills/moonscribe-ascii/references/shaders.glsl
//
// ATLAS CONTRACT:
//   - Single monospace font atlas arranged in a 16 cols x 8 rows grid (128 glyphs).
//   - Sample with NEAREST filtering (or crisp SDF threshold) to keep glyphs sharp.
//   - Suggested pre-sorted glyph ramp bands packed into atlas rows:
//       Row 0 (0..15)   Stone/Ruins (dark -> bright):  ` . , ; : ~ + ( ) | \ / o x z c
//       Row 1 (16..31)  Stone/Ruins bright tail:       r s u w q p b d % & $ 0 Q 8 B #
//       Row 2 (32..47)  Chainmail/Metal specular:      . : - ~ o * + x 8 Q B % # W M @
//       Row 3 (48..55)  Grass/Hair directional ticks:  ' , ` / | \ * .
//       Row 4 (64..79)  Water/Ripple/Waterfall:        . : - ~ = ^ ~ - | ! : . * o O @
//                                                      (slot 5 was a wave glyph; ASCII stand-in '^')
//       Row 5 (80..87)  Weather (rain & splashes):     / | \ . , v o *
//
// MRT OUTPUT CONTRACT (for Selective Emissive Bloom):
//   layout(location = 0) out vec4 oColor;     // Main shaded scene
//   layout(location = 1) out vec4 oEmissive;  // Emissive-only buffer (torches, eyes, cyan UI)
// ============================================================================


// ============================================================================
// SHARED GLSL HELPERS (Prepend to fragment/vertex shaders as needed)
// ============================================================================
/* --- BEGIN SHARED_COMMON --- */
precision highp float;
precision highp int;

#define MAX_LIGHTS 8
#define MAX_RIPPLES 8

// Material IDs
const float MAT_STONE     = 0.0;
const float MAT_GRASS     = 1.0;
const float MAT_CHAINMAIL = 2.0;
const float MAT_WATER     = 3.0;
const float MAT_WATERFALL = 4.0;
const float MAT_HAIR      = 5.0;

// Hash & 2D Value Noise (fast, deterministic wind + cloud shadows)
float hash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float noise2D(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm2D(vec2 p) {
  float v = 0.0;
  float amp = 0.5;
  for (int i = 0; i < 3; i++) {
    v += amp * noise2D(p);
    p = p * 2.03 + vec2(17.1, 31.7);
    amp *= 0.5;
  }
  return v;
}

// Sample a specific glyph index from a 16x8 monospace atlas
float sampleGlyphAtlas(sampler2D atlas, int glyphIdx, vec2 cellUv) {
  int clamped = clamp(glyphIdx, 0, 127);
  float col = float(clamped % 16);
  float row = float(clamped / 16);
  vec2 atlasUv = (vec2(col, row) + clamp(cellUv, 0.001, 0.999)) / vec2(16.0, 8.0);
  return texture(atlas, atlasUv).r;
}

// Drifting cloud shadow multiplier (0.55 under heavy cloud, 1.0 in open moonlight)
float sampleCloudShadow(vec2 worldXY, float time, vec2 windDir) {
  vec2 cloudUv = worldXY * 0.015 - windDir * time * 0.08;
  float cloud = fbm2D(cloudUv);
  return mix(1.0, 0.52, smoothstep(0.45, 0.78, cloud));
}

// Radial fog-of-war + subtle cursor-directed inspection cone
float computeVisibility(
  vec2 worldXY,
  vec2 playerXY,
  vec2 cursorXY,
  float sightRadius,
  float coneLength,
  float coneHalfCos
) {
  vec2 toFrag = worldXY - playerXY;
  float dist = length(toFrag);

  // Base radial visibility around player
  float radial = 1.0 - smoothstep(sightRadius * 0.55, sightRadius, dist);

  // Subtle cursor-directed visibility cone
  vec2 lookDir = normalize(cursorXY - playerXY + vec2(1e-5));
  vec2 fragDir = toFrag / max(dist, 1e-5);
  float align = dot(lookDir, fragDir);
  float coneMask = smoothstep(coneHalfCos - 0.12, coneHalfCos + 0.08, align);
  float coneDist = 1.0 - smoothstep(coneLength * 0.65, coneLength, dist);
  float cone = coneMask * coneDist * 0.85;

  return clamp(max(radial, cone), 0.0, 1.0);
}
/* --- END SHARED_COMMON --- */


// ============================================================================
// PASS 1: INSTANCED 2D NORMAL-MAPPED GLYPH ENGINE
// Handles stone ruins, composite mossy structures, armor/chainmail, & enemies.
// Supports heterogeneous per-material grid scales & glyph sub-ramps.
// ============================================================================

/* --- BEGIN PASS1_GLYPH_VERT --- */
#version 300 es
precision highp float;

// Per-vertex unit quad [-0.5, 0.5]
layout(location = 0) in vec2 aQuadPos;

// Per-instance attributes (divisor = 1)
layout(location = 1) in vec3 aWorldPos;      // (x, y) isometric ground, z = elevation
layout(location = 2) in vec2 aScaleAngle;    // x = cell world size, y = base rotation rad
layout(location = 3) in vec2 aGlyphRange;    // x = atlas start index, y = ramp length
layout(location = 4) in vec3 aCellNormal;    // fallback procedural normal if uUseNormalMap == 0
layout(location = 5) in vec2 aAssetUv;       // UV into asset normal/albedo map
layout(location = 6) in vec4 aBaseColor;     // rgb = material tint, a = emissive mask [0..1]
layout(location = 7) in vec2 aMeta;          // x = materialId, y = destructible/shatter seed

uniform mat4 uViewProj;
uniform float uElevationScale;               // vertical lift multiplier for 2.5D depth

out vec2 vCellUv;
out vec3 vWorldPos;
out vec3 vCellNormal;
out vec2 vAssetUv;
out vec2 vGlyphRange;
out vec4 vBaseColor;
out float vMaterialId;

void main() {
  float c = cos(aScaleAngle.y);
  float s = sin(aScaleAngle.y);
  vec2 rotated = mat2(c, -s, s, c) * (aQuadPos * aScaleAngle.x);

  // Isometric 2.5D projection: elevation lifts along screen Y
  vec3 pos = vec3(
    aWorldPos.x + rotated.x,
    aWorldPos.y + rotated.y + aWorldPos.z * uElevationScale,
    aWorldPos.z
  );

  vCellUv     = aQuadPos + 0.5;
  vWorldPos   = aWorldPos;
  vCellNormal = normalize(aCellNormal);
  vAssetUv    = aAssetUv;
  vGlyphRange = aGlyphRange;
  vBaseColor  = aBaseColor;
  vMaterialId = aMeta.x;

  gl_Position = uViewProj * vec4(pos.xy, -aWorldPos.y * 0.0001 - aWorldPos.z * 0.00005, 1.0);
}
/* --- END PASS1_GLYPH_VERT --- */


/* --- BEGIN PASS1_GLYPH_FRAG --- */
#version 300 es
// Prepend SHARED_COMMON here

uniform sampler2D uGlyphAtlas;
uniform sampler2D uNormalMap;
uniform int uUseNormalMap;

// Dynamic lighting uniforms
uniform int   uLightCount;
uniform vec3  uLightPos[MAX_LIGHTS];         // (x, y, z height)
uniform vec3  uLightColor[MAX_LIGHTS];       // e.g. torch amber (1.0, 0.55, 0.20)
uniform vec3  uLightAtten[MAX_LIGHTS];       // x = intensity, y = linear, z = quadratic

// Global atmosphere
uniform vec3  uMoonDir;                      // normalized directional moonlight
uniform vec3  uMoonColor;                    // cool steel-blue moonlight
uniform float uAmbient;                      // keep very low (~0.06 - 0.10)
uniform float uLightningFlash;               // exponential decay [0..1] during storms
uniform float uTime;
uniform vec2  uWindDir;

// Fog of war & cursor cone
uniform vec2  uPlayerPos;
uniform vec2  uCursorPos;
uniform float uSightRadius;
uniform float uConeLength;
uniform float uConeHalfCos;

in vec2  vCellUv;
in vec3  vWorldPos;
in vec3  vCellNormal;
in vec2  vAssetUv;
in vec2  vGlyphRange;
in vec4  vBaseColor;
in float vMaterialId;

layout(location = 0) out vec4 oColor;
layout(location = 1) out vec4 oEmissive;

void main() {
  // 1. Resolve 2D normal map or fallback per-cell surface normal
  vec3 N = vCellNormal;
  if (uUseNormalMap == 1) {
    vec3 mapN = texture(uNormalMap, vAssetUv).rgb * 2.0 - 1.0;
    N = normalize(mapN);
  }

  // 2. Cloud shadow + directional moonlight
  float cloudMul = sampleCloudShadow(vWorldPos.xy, uTime, uWindDir);
  float moonNdotL = max(dot(N, normalize(uMoonDir)), 0.0);
  vec3 accumLight = vec3(uAmbient) + uMoonColor * moonNdotL * 0.32 * cloudMul;

  // 3. Accumulate point lights (torches, ember halos, spell casts)
  float specAccum = 0.0;
  vec3 viewDir = vec3(0.0, -0.45, 0.89); // isometric camera angle

  for (int i = 0; i < MAX_LIGHTS; i++) {
    if (i >= uLightCount) break;
    vec3 Lvec = uLightPos[i] - vWorldPos;
    float dist = length(Lvec);
    vec3 L = Lvec / max(dist, 1e-4);

    float atten = uLightAtten[i].x / (1.0 + uLightAtten[i].y * dist + uLightAtten[i].z * dist * dist);
    float ndotl = max(dot(N, L), 0.0);

    // Metallic chainmail gets crisp Blinn-Phong specular shift across curved normals
    if (abs(vMaterialId - MAT_CHAINMAIL) < 0.5) {
      vec3 H = normalize(L + viewDir);
      float spec = pow(max(dot(N, H), 0.0), 28.0);
      specAccum += spec * atten * 0.85;
    }

    accumLight += uLightColor[i] * (ndotl * atten);
  }

  // 4. Lightning flash overrides darkness momentarily across terrain
  accumLight += vec3(0.88, 0.94, 1.0) * uLightningFlash * 1.15;

  // 5. Fog of war (hostile glowing eyes bypass fog when emissive > 0.9)
  float vis = computeVisibility(
    vWorldPos.xy, uPlayerPos, uCursorPos,
    uSightRadius, uConeLength, uConeHalfCos
  );
  float emissiveMask = vBaseColor.a;
  float effectiveVis = (emissiveMask > 0.9) ? 1.0 : mix(0.08, 1.0, vis);

  // 6. Scalar luminance drives BOTH glyph density index and RGB brightness
  float rawLum = dot(accumLight, vec3(0.299, 0.587, 0.114)) + specAccum;
  float lum = clamp(rawLum * effectiveVis + emissiveMask * 0.95, 0.0, 1.0);

  // Discard completely dark non-emissive cells so void (#05070a) dominates
  if (lum < 0.035 && emissiveMask < 0.05) discard;

  int startIdx = int(vGlyphRange.x + 0.5);
  int rampLen  = max(int(vGlyphRange.y + 0.5), 1);
  int offset   = int(floor(lum * float(rampLen - 1) + 0.001));
  int glyphIdx = startIdx + clamp(offset, 0, rampLen - 1);

  float glyphMask = sampleGlyphAtlas(uGlyphAtlas, glyphIdx, vCellUv);
  if (glyphMask < 0.35) discard;

  // 7. Shade foreground with obsidian shadow tint -> lit material tint
  vec3 shadowTint = vec3(0.03, 0.05, 0.07);
  vec3 litColor = vBaseColor.rgb * accumLight + vec3(specAccum * 0.9);
  vec3 finalRgb = mix(shadowTint, litColor, clamp(lum * 1.15, 0.0, 1.0)) * effectiveVis;

  // Emissive override (torches, halos, glowing eyes, spell runes)
  vec3 emissiveRgb = vBaseColor.rgb * emissiveMask * (1.2 + 0.3 * sin(uTime * 6.0));
  finalRgb += emissiveRgb;

  oColor = vec4(finalRgb, glyphMask);
  oEmissive = vec4(emissiveRgb * glyphMask, 1.0);
}
/* --- END PASS1_GLYPH_FRAG --- */


// ============================================================================
// PASS 2: WIND-REACTIVE MICRO-VECTOR GRASS & CHARACTER HAIR
// Designed for 100k - 3M+ instanced micro-slashes ('/', '|', '\', ',', '*').
// Dynamically bends with Perlin/fbm wind gusts + entity trample/velocity lag.
// ============================================================================

/* --- BEGIN PASS2_GRASS_VERT --- */
#version 300 es
// Prepend SHARED_COMMON here

layout(location = 0) in vec2 aQuadPos;       // unit quad [-0.5, 0.5]
layout(location = 1) in vec3 aBladePos;      // (x, y) ground pos, z = elevation
layout(location = 2) in vec4 aBladeParams;   // x = scale, y = windPhase, z = isFlower [0/1], w = isHair [0/1]
layout(location = 3) in vec3 aBladeColor;    // desaturated pine/moss or hair tint

uniform mat4  uViewProj;
uniform float uTime;
uniform float uElevationScale;
uniform vec2  uWindDir;                      // normalized prevailing wind direction
uniform float uWindStrength;                 // 0.2 gentle breeze -> 1.2 storm gale
uniform vec2  uEntityPos;                    // player/actor XY for grass trample or hair anchor
uniform vec2  uEntityVel;                    // actor velocity vector (drives hair drag)

out vec2  vCellUv;
out vec3  vWorldPos;
out vec3  vBladeColor;
out float vBendAmount;                       // [-1, 1] selects '\', '|', or '/' glyph
out float vIsFlower;

void main() {
  float scale    = aBladeParams.x;
  float phase    = aBladeParams.y;
  float isFlower = aBladeParams.z;
  float isHair   = aBladeParams.w;

  // 1. Continuous 2D wind field + gust waves across terrain
  vec2 windSample = aBladePos.xy * 0.06 - uWindDir * (uTime * (0.9 + uWindStrength * 0.8));
  float gust = fbm2D(windSample) * 2.0 - 0.65;
  float flutter = sin(uTime * 3.8 + phase * 6.2831 + aBladePos.x * 0.25) * 0.22;
  float windBend = (gust + flutter) * uWindStrength;

  // 2. Entity interaction: grass parts/tramples radially; hair lags behind movement
  vec2 displace = vec2(0.0);
  if (isHair > 0.5) {
    // Hair drags opposite actor velocity with micro-flutter
    displace = -uEntityVel * 0.35 + uWindDir * (windBend * 0.25);
    windBend = clamp(-uEntityVel.x * 0.45 + windBend * 0.35, -1.0, 1.0);
  } else {
    vec2 away = aBladePos.xy - uEntityPos;
    float d = length(away);
    float trample = (1.0 - smoothstep(0.0, 1.8, d));
    vec2 pushDir = away / max(d, 1e-4);
    displace = pushDir * trample * 0.55;
    windBend = clamp(windBend + pushDir.x * trample * 1.1, -1.0, 1.0);
  }

  // 3. Shear only the top half of the glyph quad so roots remain anchored
  float tipFactor = clamp(aQuadPos.y + 0.5, 0.0, 1.0);
  vec2 localPos = aQuadPos * scale;
  localPos.x += windBend * tipFactor * scale * 0.65 + displace.x * tipFactor;
  localPos.y += displace.y * tipFactor * 0.35;

  vec2 screenXY = vec2(
    aBladePos.x + localPos.x,
    aBladePos.y + localPos.y + aBladePos.z * uElevationScale
  );

  vCellUv     = aQuadPos + 0.5;
  vWorldPos   = aBladePos;
  vBladeColor = aBladeColor;
  vBendAmount = windBend;
  vIsFlower   = isFlower;

  gl_Position = uViewProj * vec4(screenXY, -aBladePos.y * 0.0001 - aBladePos.z * 0.00005, 1.0);
}
/* --- END PASS2_GRASS_VERT --- */


/* --- BEGIN PASS2_GRASS_FRAG --- */
#version 300 es
// Prepend SHARED_COMMON here

uniform sampler2D uGlyphAtlas;
uniform int   uLightCount;
uniform vec3  uLightPos[MAX_LIGHTS];
uniform vec3  uLightColor[MAX_LIGHTS];
uniform vec3  uLightAtten[MAX_LIGHTS];
uniform float uAmbient;
uniform float uLightningFlash;
uniform float uTime;
uniform vec2  uWindDir;

// Fog of war
uniform vec2  uPlayerPos;
uniform vec2  uCursorPos;
uniform float uSightRadius;
uniform float uConeLength;
uniform float uConeHalfCos;

in vec2  vCellUv;
in vec3  vWorldPos;
in vec3  vBladeColor;
in float vBendAmount;
in float vIsFlower;

layout(location = 0) out vec4 oColor;
layout(location = 1) out vec4 oEmissive;

void main() {
  // 1. Choose directional micro-vector glyph from Row 3 (indices 48..55):
  //    48:'  49:,  50:`  51:/  52:|  53:\  54:*  55:.
  int glyphIdx = 52; // upright '|'
  if (vIsFlower > 0.5) {
    glyphIdx = 54;   // tiny flower/dew '*'
  } else if (vBendAmount > 0.28) {
    glyphIdx = 51;   // leaning right '/'
  } else if (vBendAmount < -0.28) {
    glyphIdx = 53;   // leaning left '\'
  }

  float mask = sampleGlyphAtlas(uGlyphAtlas, glyphIdx, vCellUv);
  if (mask < 0.35) discard;

  // 2. Lighting + drifting cloud shadows
  float cloudMul = sampleCloudShadow(vWorldPos.xy, uTime, uWindDir);
  vec3 accumLight = vec3(uAmbient + 0.14 * cloudMul);

  // Subtle upward normal tilted slightly by wind bend for shimmer in moonlight/torchlight
  vec3 N = normalize(vec3(vBendAmount * 0.35, -0.2, 0.92));

  for (int i = 0; i < MAX_LIGHTS; i++) {
    if (i >= uLightCount) break;
    vec3 Lvec = uLightPos[i] - vWorldPos;
    float dist = length(Lvec);
    float atten = uLightAtten[i].x / (1.0 + uLightAtten[i].y * dist + uLightAtten[i].z * dist * dist);
    float ndotl = max(dot(N, Lvec / max(dist, 1e-4)), 0.0);
    accumLight += uLightColor[i] * (0.45 + 0.55 * ndotl) * atten;
  }

  accumLight += vec3(0.85, 0.95, 1.0) * uLightningFlash;

  // 3. Soft fake grounded shadow directly under player feet
  float underPlayer = 1.0 - smoothstep(0.25, 0.95, length((vWorldPos.xy - uPlayerPos) * vec2(1.0, 1.85)));
  float shadowMul = mix(1.0, 0.22, underPlayer);

  // 4. Fog of war
  float vis = computeVisibility(
    vWorldPos.xy, uPlayerPos, uCursorPos,
    uSightRadius, uConeLength, uConeHalfCos
  );

  // Tip-to-root vertical gradient grounds dense grass cleanly
  float rootDarken = mix(0.45, 1.05, vCellUv.y);
  vec3 rgb = vBladeColor * accumLight * rootDarken * shadowMul * mix(0.06, 1.0, vis);

  oColor = vec4(rgb, mask);
  oEmissive = vec4(0.0, 0.0, 0.0, 1.0);
}
/* --- END PASS2_GRASS_FRAG --- */


// ============================================================================
// PASS 3: ISOMETRIC WATER REFLECTIONS, RIVER FLOW & OVAL RIPPLES
// Features inverted shoreline reflection sampling, parallax moon & clouds,
// vertically compressed isometric oval ripples, and submerged-depth tinting.
// ============================================================================

/* --- BEGIN PASS3_WATER_VERT --- */
#version 300 es
precision highp float;

layout(location = 0) in vec2 aPos;           // world-space water plane quad
layout(location = 1) in vec2 aUv;

uniform mat4 uViewProj;

out vec2 vWorldXY;
out vec2 vScreenUv;

void main() {
  vec4 clip = uViewProj * vec4(aPos, 0.0, 1.0);
  vWorldXY  = aPos;
  vScreenUv = clip.xy / clip.w * 0.5 + 0.5;
  gl_Position = clip;
}
/* --- END PASS3_WATER_VERT --- */


/* --- BEGIN PASS3_WATER_FRAG --- */
#version 300 es
// Prepend SHARED_COMMON here

uniform sampler2D uGlyphAtlas;
uniform sampler2D uReflectionTex;            // pre-rendered flipped shoreline/trees FBO
uniform sampler2D uSubmergedTex;             // optional underwater stairs/temple pass

uniform float uTime;
uniform vec2  uCellSize;                     // world-space water ASCII cell size, e.g. (0.35, 0.45)
uniform vec2  uFlowDir;                      // normalized river flow vector
uniform float uFlowSpeed;
uniform vec2  uCameraPos;                    // drives moon & sky parallax
uniform vec2  uMoonAnchor;                   // base world-space moon reflection coordinate
uniform float uMoonRadius;                   // e.g. 2.2 world units
uniform float uSubmergedAlpha;               // 0.0 river, 0.45 flooded dungeon stairs
uniform float uLightningFlash;

// Interactive & raindrop ripples: xy = world origin, z = spawnTime, w = maxRadius
uniform int  uRippleCount;
uniform vec4 uRipples[MAX_RIPPLES];

in vec2 vWorldXY;
in vec2 vScreenUv;

layout(location = 0) out vec4 oColor;
layout(location = 1) out vec4 oEmissive;

void main() {
  // 1. Snap coordinates to the water's dedicated ASCII grid
  vec2 gridId = floor(vWorldXY / uCellSize);
  vec2 cellUv = fract(vWorldXY / uCellSize);
  vec2 cellWorld = (gridId + 0.5) * uCellSize;

  // 2. River flow wave distortion
  vec2 flowUv = cellWorld * 0.38 - uFlowDir * (uTime * uFlowSpeed);
  float waveA = fbm2D(flowUv);
  float waveB = fbm2D(flowUv * 1.85 + vec2(4.2, -2.9) - uFlowDir * uTime * uFlowSpeed * 0.6);
  float surfaceRipple = (waveA * 0.6 + waveB * 0.4);

  // 3. Vertically compressed ISOMETRIC OVAL ripples (scaleY ~ 0.48, never circular)
  float ovalRingEnergy = 0.0;
  for (int i = 0; i < MAX_RIPPLES; i++) {
    if (i >= uRippleCount) break;
    float age = uTime - uRipples[i].z;
    if (age < 0.0 || age > 2.4) continue;

    vec2 delta = cellWorld - uRipples[i].xy;
    // Compress Y axis by dividing delta.y by 0.48 so constant radius forms a flat isometric oval
    float ovalDist = length(vec2(delta.x, delta.y / 0.48));
    float ringR = mix(0.2, uRipples[i].w, age / 2.4);
    float ring = exp(-pow((ovalDist - ringR) * 4.5, 2.0));
    float fade = (1.0 - age / 2.4);
    ovalRingEnergy += ring * fade;
  }

  // 4. Sample inverted shoreline reflection with horizontal ripple shimmer
  vec2 reflOffset = vec2((surfaceRipple - 0.5) * 0.018 + ovalRingEnergy * 0.012, 0.0);
  vec2 reflUv = clamp(vec2(vScreenUv.x, 1.0 - vScreenUv.y) + reflOffset, 0.002, 0.998);
  vec3 shorelineRefl = texture(uReflectionTex, reflUv).rgb * 0.65;

  // 5. Faked night sky, drifting cloud reflection & parallax-adjusted moon
  vec2 parallaxMoon = uMoonAnchor + uCameraPos * 0.72;
  vec2 moonDelta = cellWorld - parallaxMoon;
  // Slightly elongate moon reflection vertically along water ripples
  float moonDist = length(vec2(moonDelta.x + (surfaceRipple - 0.5) * 0.75, moonDelta.y * 0.85));
  float moonDisc = 1.0 - smoothstep(uMoonRadius * 0.72, uMoonRadius, moonDist);
  float moonShimmer = exp(-abs(moonDelta.x) * 0.9) * smoothstep(uMoonRadius * 2.8, 0.0, abs(moonDelta.y)) * surfaceRipple * 0.55;
  float moonMask = clamp(moonDisc + moonShimmer, 0.0, 1.0);

  float cloudRefl = smoothstep(0.48, 0.80, fbm2D(cellWorld * 0.025 + uCameraPos * 0.01 - vec2(uTime * 0.04, 0.0)));

  // 6. Optional submerged dungeon architecture underneath translucent water plane
  vec3 submergedCol = texture(uSubmergedTex, vScreenUv + reflOffset * 0.5).rgb * uSubmergedAlpha;

  // 7. Combine water color palette (deep navy -> submerged teal -> cyan -> moonlight white)
  vec3 deepNavy  = vec3(0.031, 0.094, 0.149); // #081826
  vec3 tealMid   = vec3(0.051, 0.231, 0.275); // #0d3b46
  vec3 cyanGlint = vec3(0.220, 0.910, 1.000); // #38e8ff
  vec3 moonWhite = vec3(0.902, 0.945, 1.000); // #e6f1ff

  vec3 waterColor = mix(deepNavy, tealMid, surfaceRipple * 0.85);
  waterColor = mix(waterColor, waterColor * 1.35 + vec3(0.06, 0.10, 0.14), cloudRefl * 0.45);
  waterColor += shorelineRefl;
  waterColor = mix(waterColor, submergedCol + tealMid * 0.35, clamp(uSubmergedAlpha * 0.75, 0.0, 0.65));
  waterColor = mix(waterColor, cyanGlint, clamp(ovalRingEnergy * 0.85, 0.0, 0.85));
  waterColor = mix(waterColor, moonWhite, moonMask * 0.92);
  waterColor += vec3(0.75, 0.88, 1.0) * uLightningFlash * 0.65;

  // 8. Quantize brightness & ripple state into Row 4 water ASCII glyphs (64..79)
  float lum = clamp(dot(waterColor, vec3(0.299, 0.587, 0.114)) + ovalRingEnergy * 0.35, 0.0, 1.0);
  int glyphIdx = 64 + int(floor(lum * 7.0)); // . : - ~ = ^ (ramp slots 0..6)
  if (moonMask > 0.65) {
    glyphIdx = 78; // dense bright 'O' / '@' for moon disc reflection
  } else if (ovalRingEnergy > 0.35) {
    glyphIdx = 68; // crisp '=' ripple crest
  }

  float mask = sampleGlyphAtlas(uGlyphAtlas, glyphIdx, cellUv);

  // Keep deep river floor visible between water characters
  vec3 baseBg = mix(deepNavy * 0.65, submergedCol, uSubmergedAlpha);
  vec3 finalRgb = mix(baseBg, waterColor, mask);

  // Subtle bloom only on bright moon reflection & cyan ripple glints
  float glintEmissive = clamp((moonMask - 0.55) * 1.4 + (ovalRingEnergy - 0.45) * 0.9, 0.0, 1.0);
  oColor = vec4(finalRgb, 1.0);
  oEmissive = vec4(waterColor * glintEmissive * mask * 0.55, 1.0);
}
/* --- END PASS3_WATER_FRAG --- */


// ============================================================================
// PASS 4: DYNAMIC WEATHER (DIAGONAL RAIN + SURFACE SPLASH GLYPHS)
//         & SELECTIVE EMISSIVE BLOOM COMPOSITE
// ============================================================================

/* --- BEGIN PASS4_RAIN_COMPOSITE_VERT --- */
#version 300 es
precision highp float;

// Full-screen triangle (no VBO needed: gl.drawArrays(gl.TRIANGLES, 0, 3))
out vec2 vUv;

void main() {
  vec2 pos = vec2((gl_VertexID == 1) ? 3.0 : -1.0, (gl_VertexID == 2) ? 3.0 : -1.0);
  vUv = pos * 0.5 + 0.5;
  gl_Position = vec4(pos, 0.0, 1.0);
}
/* --- END PASS4_RAIN_COMPOSITE_VERT --- */


/* --- BEGIN PASS4_RAIN_COMPOSITE_FRAG --- */
#version 300 es
// Prepend SHARED_COMMON here

uniform sampler2D uSceneTex;                 // Pass 1-3 oColor
uniform sampler2D uEmissiveTex;              // Pass 1-3 oEmissive
uniform sampler2D uGlyphAtlas;

uniform vec2  uResolution;
uniform float uTime;
uniform float uRainIntensity;                // 0.0 clear -> 1.0 heavy thunderstorm
uniform float uLightningFlash;               // 0.0 -> 1.0 flash burst
uniform float uBloomStrength;                // keep subtle (~0.55 - 0.85)

in vec2 vUv;
out vec4 oFinal;

// Compact 9-tap selective bloom kernel strictly over the emissive buffer
vec3 sampleSelectiveBloom(sampler2D tex, vec2 uv, vec2 texel) {
  vec3 sum = texture(tex, uv).rgb * 0.24;
  vec2 offsets[8] = vec2[8](
    vec2( 1.0,  0.0), vec2(-1.0,  0.0), vec2( 0.0,  1.0), vec2( 0.0, -1.0),
    vec2( 1.0,  1.0), vec2(-1.0,  1.0), vec2( 1.0, -1.0), vec2(-1.0, -1.0)
  );
  for (int i = 0; i < 8; i++) {
    sum += texture(tex, uv + offsets[i] * texel * 2.5).rgb * 0.065;
    sum += texture(tex, uv + offsets[i] * texel * 5.5).rgb * 0.030;
  }
  return sum;
}

void main() {
  vec2 texel = 1.0 / uResolution;
  vec3 scene = texture(uSceneTex, vUv).rgb;
  vec3 bloom = sampleSelectiveBloom(uEmissiveTex, vUv, texel) * uBloomStrength;

  // 1. Diagonal Falling ASCII Rain + Grounded Surface-Impact Splash Glyphs
  vec3 rainOverlay = vec3(0.0);
  if (uRainIntensity > 0.01) {
    // A) Falling diagonal rain streaks (Row 5 index 80: '/')
    vec2 rainGrid = vec2(uResolution.x / 10.0, uResolution.y / 16.0);
    vec2 shearedUv = vec2(vUv.x + vUv.y * 0.22, vUv.y);
    vec2 dropCoord = shearedUv * rainGrid + vec2(0.0, uTime * 26.0);
    vec2 dropId = floor(dropCoord);
    vec2 dropCellUv = fract(dropCoord);

    float dropSeed = hash21(vec2(dropId.x, floor(dropId.y * 0.25)));
    float isDrop = step(1.0 - 0.045 * uRainIntensity, dropSeed);
    float dropMask = sampleGlyphAtlas(uGlyphAtlas, 80, dropCellUv) * isDrop;

    // B) Brief stochastic surface-impact splash glyphs (Row 5 indices 83..87: . , v o *)
    vec2 splashGrid = vec2(uResolution.x / 14.0, uResolution.y / 14.0);
    vec2 splashId = floor(vUv * splashGrid);
    vec2 splashCellUv = fract(vUv * splashGrid);

    float timeBucket = floor(uTime * 6.5 + hash21(splashId) * 12.0);
    float bucketPhase = fract(uTime * 6.5 + hash21(splashId) * 12.0);
    float splashSeed = hash21(splashId + timeBucket * 19.37);
    float isSplash = step(1.0 - 0.022 * uRainIntensity, splashSeed);

    // Animate splash glyph from '.' -> 'v' -> 'o' then fade out
    int splashGlyph = (bucketPhase < 0.35) ? 83 : ((bucketPhase < 0.70) ? 85 : 86);
    float splashFade = 1.0 - smoothstep(0.55, 1.0, bucketPhase);
    float splashMask = sampleGlyphAtlas(uGlyphAtlas, splashGlyph, splashCellUv) * isSplash * splashFade;

    vec3 rainColor = mix(vec3(0.42, 0.56, 0.68), vec3(0.92, 0.97, 1.0), uLightningFlash);
    rainOverlay = rainColor * (dropMask * 0.42 + splashMask * 0.72);
  }

  // 2. Combine scene + selective emissive bloom + weather
  vec3 color = scene + bloom + rainOverlay;

  // 3. Deep obsidian edge vignette (preserves #05070a dark-fantasy framing)
  vec2 centered = vUv * 2.0 - 1.0;
  float vignette = 1.0 - smoothstep(0.58, 1.38, dot(centered, centered));
  color = mix(vec3(0.020, 0.027, 0.039), color, clamp(vignette + 0.18, 0.0, 1.0));

  // Subtle ACES-like filmic rolloff so emissive highlights never clip harshly
  color = (color * (2.51 * color + 0.03)) / (color * (2.43 * color + 0.59) + 0.14);

  oFinal = vec4(clamp(color, 0.0, 1.0), 1.0);
}
/* --- END PASS4_RAIN_COMPOSITE_FRAG --- */
