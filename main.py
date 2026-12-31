
import random
import json
from fastmcp import FastMCP

mcp = FastMCP("Remote Testing Server")


@mcp.tool()
def add_numbers(a: float, b: float) -> dict:
    """Add two numbers and return the result."""
    return {
        "number1": a,
        "number2": b,
        "result": a + b
    }


@mcp.tool()
def random_number(min_value: int, max_value: int) -> dict:
    """Generate a random integer within the given range."""
    if min_value > max_value:
        return {"error": "Minimum value cannot be greater than maximum value."}

    return {
        "min_value": min_value,
        "max_value": max_value,
        "random_number": random.randint(min_value, max_value)
    }


@mcp.resource("server://info")
def server_info() -> str:
    """Get server information in JSON format."""
    info = {
        "server_name": "Remote Testing Server",
        "status": "running",
        "available_tools": [
            "add_numbers",
            "random_number"
        ],
        "available_resources": [
            "server://info"
        ]
    }

    return json.dumps(info, indent=4)


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
