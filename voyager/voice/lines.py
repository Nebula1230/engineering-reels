"""Voiceover for the 60 s Voyager action reel (global timeline, seconds)."""
_LINES = [
    (0.5, 'September fifth, nineteen seventy-seven. Ignition.'),
    (4.4, 'On board: a probe with less memory than one photo on your phone.'),
    (9.3, 'Jupiter. Slingshot.'),
    (13.6, 'And on its moon Io, volcanoes, erupting. Nobody expected that.'),
    (18.4, "Saturn. Then Titan whips it out of the planets' plane. Forever."),
    (26.0, 'Nineteen ninety. It looks back... a pale blue dot.'),
    (32.3, "Twenty twelve. It smashes through the edge of the Sun's bubble. Interstellar space."),
    (39.2, 'Its signal races home at light speed... and still needs a full day.'),
    (48.6, 'And on Earth, giant antennas lock on. Every. Single. Day.'),
    (54.6, 'Forty-nine years. Twenty-three watts. Still calling home.'),
]
DURATION = 60.0
LINES = [(s, (_LINES[i + 1][0] - 0.15 if i + 1 < len(_LINES) else DURATION), t) for i, (s, t) in enumerate(_LINES)]
