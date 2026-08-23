import argparse
from .fastmcp_server import create_mcp_server
from .router import ToolRouter
from .store import Store


# Temporary import compatibility for callers that used the pre-router helper.
def handle(store, name, arguments):
    return ToolRouter(store).dispatch(name, arguments)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=".data/context.db")
    store = Store(parser.parse_args(argv).database)
    try:
        create_mcp_server(store).run(transport="stdio", show_banner=False)
    finally:
        store.close()


if __name__ == "__main__":
    main()
