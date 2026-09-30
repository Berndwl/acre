"""
Launcher script for CR-LDT V4.1 Local Playground API & Dashboard.

Usage:
    python run_playground.py
    python run_playground.py --port 8080 --host 0.0.0.0
"""

import argparse
import sys
import os

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, ROOT_DIR)

import uvicorn


def main():
    parser = argparse.ArgumentParser(description="Start CR-LDT V4.1 Playground Server")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    args = parser.parse_args()

    print("=" * 65)
    print("=== CR-LDT V4.1 Local Interactive Playground & API Server ===")
    print("=" * 65)
    print(f"Server URL:     http://{args.host}:{args.port}/")
    print(f"Playground UI:  http://{args.host}:{args.port}/playground")
    print(f"Swagger Docs:   http://{args.host}:{args.port}/docs")
    print(f"ReDoc Docs:     http://{args.host}:{args.port}/redoc")
    print("=" * 65)

    uvicorn.run(
        "src.playground.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
