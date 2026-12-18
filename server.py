from mcp.server.fastmcp import FastMCP

from sales import report

server = FastMCP("retail")


@server.tool()
def sales_report(metric: str, region: str = "") -> dict:
    return report(metric, region)


if __name__ == "__main__":
    server.run()
