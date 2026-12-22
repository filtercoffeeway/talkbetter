"""Serves the built frontend so a deploy shows up on the next page load."""
from fastapi.staticfiles import StaticFiles


class FrontendFiles(StaticFiles):
    """Makes browsers revalidate the page on every load.

    Without a Cache-Control header, browsers may keep using an old index.html,
    which points at the previous build. Files under assets/ have a content hash
    in their name, so they can be cached for good.
    """

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code in (200, 304):
            response.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            )
        return response
