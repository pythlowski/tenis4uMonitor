"""Local entry point: `python src/main.py` (the container runs uvicorn directly)."""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "api.app:create_app",
        factory=True,
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", "8000")),
        workers=1,  # the fetch cycle and the cache live in this one process (ADR-0002)
    )
