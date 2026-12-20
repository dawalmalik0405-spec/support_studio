"""Run the Support Studio application for local development."""
import uvicorn


if __name__ == "__main__":
    uvicorn.run("app:app", host="localhost", port=8000, access_log=True, proxy_headers=False)
