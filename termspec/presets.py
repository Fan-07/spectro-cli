"""Named frequency-range presets offered at the interactive prompt."""

# key -> (label, min_hz, max_hz)
PRESETS = {
    "1": ("Recommended - full-spectrum overview (20 Hz - 16 kHz)", 20, 16000),
    "2": ("Full audible range (20 Hz - 20 kHz)", 20, 20000),
    "3": ("Bass / sub focus (20 Hz - 250 Hz)", 20, 250),
    "4": ("Vocal / speech range (300 Hz - 3.4 kHz)", 300, 3400),
    "5": ("Music mids (250 Hz - 4 kHz)", 250, 4000),
}

DEFAULT_CHOICE = "1"
