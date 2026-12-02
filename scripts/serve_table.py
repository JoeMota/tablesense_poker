"""Start the self-hosted poker table so a human (or the agent with --url) can play it.

    python scripts/serve_table.py --port 8765 --seed 1
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pkagent.server.table_server import main

if __name__ == "__main__":
    main()
