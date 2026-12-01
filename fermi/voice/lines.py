"""Voiceover lines and timing for the Fermi reel (shared by the Piper and Kokoro generators)."""
# (start s, text); each line may run until 0.15 s before the next one starts
_LINES = [
    (0.3, 'Something is wrong with our galaxy.'),
    (3.1, 'Billions of stars. Billions of years. It should be full of life.'),
    (7.4, 'The problem? One civilization. One self-copying probe.'),
    (11.6, 'Every copy builds more. And more. Star, by star, by star.'),
    (17.5, "Ten million years. That's all it takes, to fill the galaxy."),
    (22.8, 'So, where is everybody?'),
    (25.7, "Maybe we're the first. Or maybe, something stops every civilization, before it spreads."),
    (31.2, 'No one knows if that filter is behind us. Or ahead.'),
]
DURATION = 35.0
LINES = [(s, (_LINES[i + 1][0] - 0.15 if i + 1 < len(_LINES) else DURATION), t) for i, (s, t) in enumerate(_LINES)]
