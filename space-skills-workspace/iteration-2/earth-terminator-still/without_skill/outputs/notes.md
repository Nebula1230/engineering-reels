# Earth at the terminator: Reel cover

**Output:** `cover.png`, 1080x1920. Script: `earth_terminator.py`. Blender 4.5, Cycles CPU.

```
blender -b --factory-startup -P earth_terminator.py -- --out cover.png --pct 100 --samples 12
```

## Shot
- **Time and place:** evening over Europe in late summer. The subsolar point is at 10N 100W, so the terminator runs through western Europe and Africa. The Atlantic, Iberia and West Africa are still in daylight. Europe, the Mediterranean, the Nile and the Middle East are lit by city lights.
- **Camera:** about 8,300 km up (2.3 Earth radii from the centre), above 27N 6E. It is pitched 16 degrees north so the limb curves across the upper frame. It is rolled -14 degrees so the terminator runs diagonally (day at upper left, night at lower right). The top third is open space with real stars, left free for a title.
- **Sun:** about 99 degrees from the view direction, slightly behind the planet. The lit part is a little less than half the disk and the terminator curves gently.

## How it is built
- **Earth:** an 8k day map lit by a sun lamp. The ocean mask comes from the day map's blue-minus-red, so oceans get lower roughness and higher specular than land. The 8k night map is gamma 1.6, tinted sodium-warm and emitted only where N·L < ~0. All textures use object-space equirectangular UVs computed in the shader.
- **Clouds:** a shell at r = 1.004 with alpha from the cloud map. The clouds cast shadows and dim the city lights.
- **Atmosphere:** a shell at r = 1.05 with an analytic shader that is not a fresnel fake.
  - For each ray it computes the closest approach to Earth's centre (impact parameter b). From that it gets the column density: exp(-h/H) for limb rays and 1/mu over the disk.
  - Scattering is per-channel Rayleigh-like, `1 - exp(-tau_c * column)` with tau = (0.045, 0.11, 0.27). It is lit by sunlight that is itself extinguished along the sun path, which gives the orange and red at the terminator.
  - The shell's transparent colour is that same transmission. Cycles shadow rays that pass through it pick it up, so sunlight on the ground near the terminator is reddened physically.
  - A faint green airglow line sits about 100 km up on the night limb.
  - The scale height is exaggerated to about 35 km so the glow reads on a phone.
- **Stars:** real Hipparcos stars (V < 6.8), projected through the camera in numpy. They are coloured from B-V and added in the compositor as `render + stars * (1 - alpha)`, so they never show through the planet. The sidereal rotation is arbitrary.
- **Post:** compositor bloom (glare node), AgX Medium High Contrast, exposure +0.5.

## Artistic liberties
City lights are brighter relative to the daylit side than a single real exposure would allow. The atmosphere is somewhat thicker than real. Stars are visible next to a daylit Earth.

## Credits
Planet textures: Solar System Scope (CC BY 4.0). Stars: Hipparcos catalogue (ESA). No AI-generated imagery.

## Iterations (3 renders)
1. `previews/p1.png` (40%, 32 spp). The composition worked. Problems:
   - The haze over the disk washed out the ground.
   - The terminator was a hard straight edge.
   - Stars were missing, because a generated image does not reach the compositor in background mode. Fix: save it to EXR and reload it.
2. `previews/p2.png` (50%, 16 spp). Changes:
   - Disk haze cut to 0.38x.
   - The haze is now lit from the ray's ground point.
   - The sun was moved to 10N 100W for a gently curved terminator.
   - Result: Italy, the Nile and the Mediterranean coast read clearly. The stars were too dense.
3. `cover.png` (100%, 12 spp with OIDN, about 4.8 min while other renders shared the CPU). Changes:
   - Stars cut to V < 6.8 at about 1/3 the flux.
   - Exposure +0.5.
   - Slightly softer sodium tint.
   - Result: a 1:1 crop (`previews/crop_check.png`) is clean.

`stars_layer.exr` is the generated star layer that the compositor reads.

## Possible next steps
- Add a faint sun glint on the day-side ocean. It is not visible at this sun angle.
- If the title needs more room, pitch the camera down a few degrees.
