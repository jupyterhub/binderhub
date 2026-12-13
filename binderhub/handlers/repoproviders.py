import json

from ..base import BaseHandler


class RepoProvidersHandlers(BaseHandler):
    """Serve config"""

    async def get(self):
        config = list(self.settings["repo_provider_display_configs"].values())
        self.set_header("Content-type", "application/json")
        self.write(json.dumps(config))
