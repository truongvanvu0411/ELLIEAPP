import argparse
import os

from app.web.server import create_app


app = create_app()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Ellie Web locally.")
    parser.add_argument("--host", default=os.getenv("ELLIE_WEB_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("ELLIE_WEB_PORT", "8002")))
    return parser.parse_args()


if __name__ == "__main__":
    import uvicorn

    args = _parse_args()
    uvicorn.run(app, host=args.host, port=args.port, reload=False)
