"""Voiceover, scenario 2: Voyager tells its own story in the first person (same shots and slots as lines.py)."""
_LINES = [
    (0.5, 'I left Earth in nineteen seventy-seven.'),
    (4.4, 'My whole memory? Smaller than one photo on your phone.'),
    (9.3, 'Jupiter threw me faster.'),
    (13.6, 'On its moon Io, I saw volcanoes erupting. A first, beyond Earth.'),
    (18.6, 'Saturn.'),
    (22.0, "Then Titan flung me out of the planets' plane. No way back."),
    (26.0, 'In nineteen ninety, I turned around... and took your picture.'),
    (32.3, "In twenty twelve, I crossed the Sun's last border. Interstellar space."),
    (39.2, 'Now, when I speak... my voice takes a full day to reach you.'),
    (48.6, 'And every single day... you are still listening.'),
    (54.6, 'Forty-nine years. Twenty-three watts. Still calling home.'),
]
DURATION = 60.0
LINES = [(s, (_LINES[i + 1][0] - 0.15 if i + 1 < len(_LINES) else DURATION), t) for i, (s, t) in enumerate(_LINES)]
