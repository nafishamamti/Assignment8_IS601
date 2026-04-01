# tests/e2e/conftest.py

import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests
from playwright.sync_api import sync_playwright


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _read_process_output(process: subprocess.Popen) -> str:
    if process.stdout is None:
        return ""
    return process.stdout.read()


@pytest.fixture(scope='session')
def fastapi_server():
    """
    Start FastAPI once per test session and return its base URL.
    """
    project_root = Path(__file__).resolve().parents[1]
    host = "127.0.0.1"
    port = _find_free_port()
    server_url = f"http://{host}:{port}"
    server_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]

    # Start FastAPI app from assignment root using the same interpreter as pytest
    fastapi_process = subprocess.Popen(
        server_cmd,
        cwd=project_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    
    # Wait for the server to start by polling the root endpoint
    timeout = 30  # seconds
    start_time = time.time()
    server_up = False
    
    print(f"Starting FastAPI server with command: {' '.join(server_cmd)}")
    
    while time.time() - start_time < timeout:
        if fastapi_process.poll() is not None:
            output = _read_process_output(fastapi_process)
            raise RuntimeError(
                "FastAPI server exited before startup check completed.\n"
                f"Return code: {fastapi_process.returncode}\n"
                f"Output:\n{output}"
            )
        try:
            response = requests.get(f"{server_url}/", timeout=1)
            if response.status_code == 200:
                server_up = True
                print("FastAPI server is up and running.")
                break
        except requests.RequestException:
            pass
        time.sleep(0.5)
    
    if not server_up:
        fastapi_process.terminate()
        output = _read_process_output(fastapi_process)
        raise RuntimeError(
            "FastAPI server failed to start within timeout period.\n"
            f"Output:\n{output}"
        )
    
    yield server_url
    
    # Terminate FastAPI server
    print("Shutting down FastAPI server...")
    fastapi_process.terminate()
    try:
        fastapi_process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        fastapi_process.kill()
        fastapi_process.wait(timeout=5)
    print("FastAPI server has been terminated.")

@pytest.fixture(scope="session")
def playwright_instance_fixture():
    """
    Fixture to manage Playwright's lifecycle.
    """
    with sync_playwright() as p:
        yield p

@pytest.fixture(scope="session")
def browser(playwright_instance_fixture):
    """
    Fixture to launch a browser instance.
    """
    browser = playwright_instance_fixture.chromium.launch(headless=True)
    yield browser
    browser.close()

@pytest.fixture(scope="function")
def page(browser):
    """
    Fixture to create a new page for each test.
    """
    page = browser.new_page()
    yield page
    page.close()
