import httpx

from coppermind.tools.base import Tool, ToolError

BASE_URL = "https://krushcomics.com/api/v1"

def get_thoughts(kind: str | None = None, id: int | None = None) -> str:
    """Fetch all thoughts, one kind of thought, or a single one, as raw JSON text."""
    try:
        if kind in ["posts", "reviews"] and isinstance(id, int):
            resp = httpx.get(
                f"{BASE_URL}/thoughts/{kind}/{id}/",
                headers={"Accept": "application/json"},
                timeout=10,
            )
        elif kind in ["posts", "reviews"] and id == None:
            resp = httpx.get(
                f"{BASE_URL}/thoughts/{kind}/",
                headers={"Accept": "application/json"},
                timeout=10
            )
        elif kind == None and id == None:
            resp = httpx.get(
                f"{BASE_URL}/thoughts/",
                headers={"Accept": "application/json"},
                timeout=10,
            )
        else:
            raise ToolError("kind must be 'posts' or 'reviews', and id must be an integer used with kind.")
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise ToolError(f"Couldn't fetch thoughts: {e}") from e

    return resp.text

def get_projects(id: int | None = None) -> str:
    """Fetch every project from the website and return the raw JSON text."""
    try:
        if id is not None and isinstance(id, int):
            resp = httpx.get(
                f"{BASE_URL}/projects/{id}/",
                headers = {"Accept": "application/json"},
                timeout=10,
            )
        else:
            resp = httpx.get(
                f"{BASE_URL}/projects/",
                headers={"Accept": "application/json"},
                timeout=10,
            )
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise ToolError(f"Couldn't fetch projects: {e}") from e

    return resp.text

def website_tools() -> list[Tool]:
    """The website group."""
    return [
        Tool(
            name="get_thoughts",
            description=(
                "Perform a GET request to Jake's website, krushcomics.com, and retrieve a list "
                "of all thoughts posted there. Thoughts include Posts and Reviews. "
                "Pass kind to get only posts or only reviews, or kind and id to get a single one."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": ["posts", "reviews"],
                        "description": "Which kind of thought to retrieve. Leave out for all.",
                    },
                    "id": {
                        "type": "integer",
                        "description": "The id of one post or review. Requires kind.",
                    },
                },
                "required": []
            },
            function=get_thoughts,
            group="website",
        ),
        Tool(
            name="get_projects",
            description=(
                "Perform a GET request to Jake's website, krushcomics.com, and retrieve a list " \
                "of all projects posted there. Projects include programming projects and " \
                "homelab related projects."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "An integer id that can be passed to retrieve a specific project."
                    }
                },
                "required": []
            },
            function=get_projects,
            group="website",
        )
    ]