#!/usr/bin/env python
"""
Quick start script to run both backend and frontend.

Usage:
    python scripts/run.py [backend|frontend|both]
"""

import subprocess
import sys
import time
import threading
import os


def run_backend():
    """Start the FastAPI backend server."""
    print("🚀 Starting backend server on http://localhost:8000")
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "backend.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ])


def run_frontend():
    """Start the Streamlit frontend."""
    print("🎨 Starting frontend on http://localhost:8501")
    subprocess.run([
        sys.executable, "-m", "streamlit",
        "run", "frontend/app.py",
        "--server.port", "8501"
    ])


def run_both():
    """Run both backend and frontend in separate threads."""
    # Start backend in a thread
    backend_thread = threading.Thread(target=run_backend, daemon=True)
    backend_thread.start()
    
    # Wait for backend to start
    print("⏳ Waiting for backend to start...")
    time.sleep(3)
    
    # Start frontend (this will block)
    run_frontend()


def main():
    if len(sys.argv) < 2:
        mode = "both"
    else:
        mode = sys.argv[1].lower()
    
    # Change to project root
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(project_root)
    
    if mode == "backend":
        run_backend()
    elif mode == "frontend":
        run_frontend()
    elif mode == "both":
        run_both()
    else:
        print(f"Unknown mode: {mode}")
        print("Usage: python scripts/run.py [backend|frontend|both]")
        sys.exit(1)


if __name__ == "__main__":
    main()
