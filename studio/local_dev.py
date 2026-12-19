"""Explicit local development launch. Normal uvicorn startup never registers local targets."""
import argparse

import uvicorn

from studio.policy.local import configure


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-port", type=int, default=8001)
    parser.add_argument("--allow-get", action="append")
    args = parser.parse_args()
    configure(args.target_port, args.allow_get or ["/api/health"])
    uvicorn.run("app:app", host="localhost", port=8000, access_log=False, proxy_headers=False)
