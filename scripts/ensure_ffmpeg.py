"""Install the same verified FFmpeg build as the desktop app."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from components import activate_components


if __name__ == "__main__":
    try:
        location = activate_components()
    except (OSError, ValueError) as exc:
        sys.exit(f"Installazione di FFmpeg non riuscita: {exc}")
    print(f"Componenti verificati installati in {location}")
