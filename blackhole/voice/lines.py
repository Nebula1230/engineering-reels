"""Voiceover for the 60 s black-hole reel (global timeline, seconds)."""
_LINES = [
    (0.5, "This is what a black hole really looks like. Not art. Einstein's equations, solved for every pixel."),
    (7.0, 'That glowing arc above it? The far side of the disc. Gravity bends its light up and over the top.'),
    (14.5, 'The disc spins at up to half the speed of light. The side rushing towards you blazes brighter.'),
    (24.5, 'Closer. At one and a half times the horizon, light itself can orbit. The photon sphere.'),
    (32.5, 'Now, we fall.'),
    (36.5, 'The darkness grows. The last light of the universe slides to the edges.'),
    (45.5, 'Cross the event horizon, and nothing, not even light, ever comes back out.'),
    (53.5, 'Would you jump in? Tell me below.'),
]
DURATION = 60.0
LINES = [(s, (_LINES[i + 1][0] - 0.15 if i + 1 < len(_LINES) else DURATION), t) for i, (s, t) in enumerate(_LINES)]
