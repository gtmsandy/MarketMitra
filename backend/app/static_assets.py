import re

from fastapi.staticfiles import StaticFiles


class HashedStaticFiles(StaticFiles):
    """Vite's content-hashed assets are immutable; HTML is not."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code in (200, 304) and re.search(
            r"-[A-Za-z0-9_-]{8,}\.(js|css)$", path
        ):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
