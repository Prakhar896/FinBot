import json
import sys
from pathlib import Path

# Add the app directory to sys.path so imports work correctly
app_dir = Path(__file__).parent / "app"
if str(app_dir) not in sys.path:
    sys.path.insert(0, str(app_dir))

from app.src.main import app

with open("openapi.json", "w") as f:
    json.dump(app.openapi(), f, indent=4)

