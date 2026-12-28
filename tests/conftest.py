"""Variables factices posées avant l'import de config.py : les tests tournent
sans .env, et n'utilisent jamais les vrais identifiants s'il y en a un
(load_dotenv n'écrase pas une variable déjà définie)."""

import os

for _name in ("TWITCH_TOKEN", "TWITCH_NICK", "TWITCH_CHANNEL", "TWITCH_CLIENT_ID"):
    os.environ[_name] = "test"
