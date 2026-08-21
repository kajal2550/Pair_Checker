import os
from dotenv import load_dotenv

# Load environment variables from root .env.local
load_dotenv(dotenv_path="../.env.local")

key = os.getenv("ANTHROPIC_API_KEY", "").strip()

# Check if key exists and is non-empty and not the default placeholder
is_loaded = bool(key and key != "YOUR_ANTHROPIC_KEY_HERE")

print(f"ANTHROPIC KEY LOADED: {is_loaded}")
