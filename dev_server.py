from __future__ import annotations

import uvicorn

from doctorvash.config import load_settings

if __name__ == "__main__":
    settings = load_settings()
    uvicorn.run(
        "api.index:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=True,
    )
