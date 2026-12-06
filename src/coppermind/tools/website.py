import httpx

from coppermind.tools.base import Tool, ToolError

BASE_URL = "https://krushcomics.com/api/v1"

def get_thoughts() -> str:
    """Fetch every thought from the website and return the raw JSON text."""
    try:
        resp = httpx.get(
            f"{BASE_URL}/thoughts/",
            headers={"Accept": "application/json"},
            timeout=10,
        )

        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise ToolError(f"Couldn't fetch thoughts: {e}") from e

    return resp.text

def website_tools() -> list[Tool]:
    """The website group."""
    return [
        Tool(
            name="get_thoughts",
            description=(
                "Perform a GET request to Jake's website, krushcomics.com, and retrieve a list "
                "of all thoughts posted there. Thoughts include Posts and Reviews."
            ),
            parameters={
                "type": "object",
                "properties": {},
                "required": []
            },
            function=get_thoughts,
            group="website",
        )
    ]