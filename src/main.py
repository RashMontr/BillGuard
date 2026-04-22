# Keep src/main.py usable while root main.py becomes default entry point.
from pathlib import Path
import sys

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from main import main


if __name__ == "__main__":
    main()
