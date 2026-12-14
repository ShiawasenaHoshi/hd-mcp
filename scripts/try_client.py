"""Call the server over real stdio MCP, the way Gemini/Claude would."""

import asyncio
import base64
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(args: dict, out_png: str | None) -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "hd_mcp.server"])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = await s.list_tools()
        print("tools:", [t.name for t in tools.tools])
        res = await s.call_tool("calculate_chart", args)
        for c in res.content:
            if c.type == "text":
                data = json.loads(c.text)
                print(data.get("summary_text") or data)
                print("files:", data.get("files"))
            elif c.type == "image":
                print("image:", c.mime_type, len(c.data), "b64 chars")
                if out_png:
                    open(out_png, "wb").write(base64.b64decode(c.data))
        print("isError:", res.is_error)


if __name__ == "__main__":
    asyncio.run(main(json.loads(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None))
