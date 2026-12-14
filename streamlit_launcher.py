"""Launch the local FastAPI backend before running the Streamlit UI."""

from __future__ import annotations

import os
import runpy
import subprocess
import sys
import time
from pathlib import Path

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent
LOCAL_API_URL = "http://127.0.0.1:8000"
API_BASE_URL = os.getenv("STUDENT_API_URL", LOCAL_API_URL).rstrip("/")


def start_local_backend() -> None:
    """Start Uvicorn once and wait until the local API health endpoint responds."""
    try:
        response = httpx.get(f"{API_BASE_URL}/health", timeout=1.0)
    except httpx.RequestError:
        response = None
    else:
        if response.is_success:
            return
        raise RuntimeError(
            f"A service at {API_BASE_URL} returned HTTP {response.status_code}."
        )

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=str(PROJECT_ROOT),
    )

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                "FastAPI exited before becoming healthy. Check the Streamlit app logs "
                "for the Uvicorn startup error."
            )
        try:
            response = httpx.get(f"{API_BASE_URL}/health", timeout=2.0)
        except httpx.RequestError:
            time.sleep(0.5)
            continue
        if response.is_success:
            return
        raise RuntimeError(
            f"FastAPI returned HTTP {response.status_code} during startup."
        )

    process.terminate()
    raise TimeoutError("FastAPI did not become healthy within 90 seconds.")


if API_BASE_URL in {LOCAL_API_URL, "http://localhost:8000"}:
    start_local_backend()

os.environ["STUDENT_API_URL"] = API_BASE_URL
runpy.run_path(str(PROJECT_ROOT / "streamlit_app.py"), run_name="__main__")
