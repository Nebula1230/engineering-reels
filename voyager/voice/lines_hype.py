"""Voiceover, scenario 3: hype / fast, hook first (same shots and slots as lines.py)."""
_LINES = [
    (0.4, 'Nineteen seventy-seven. Liftoff for the farthest machine we ever built.'),
    (4.4, 'Sixty-nine kilobytes of memory. Less than one photo on your phone.'),
    (9.3, 'Jupiter. Gravity slingshot. Free speed.'),
    (13.6, 'Io? Erupting volcanoes. The first ever seen beyond Earth.'),
    (18.6, 'Saturn. Straight through the ring plane.'),
    (22.0, 'Titan flings it up and out. Forever.'),
    (26.0, 'Nineteen ninety. It looks back. All of humanity... smaller than a pixel.'),
    (32.3, "Twenty twelve. It breaks out of the Sun's bubble. First ever in interstellar space."),
    (39.2, 'Right now, its signal flies at the speed of light... and still takes twenty-four hours to reach us.'),
    (48.6, 'And giant dishes on Earth still catch it. Every. Single. Day.'),
    (54.6, 'Forty-nine years. Twenty-three watts. Still calling home.'),
]
DURATION = 60.0
LINES = [(s, (_LINES[i + 1][0] - 0.15 if i + 1 < len(_LINES) else DURATION), t) for i, (s, t) in enumerate(_LINES)]
