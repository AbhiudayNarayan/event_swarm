"""A MongoDB that exists only while it is used."""

import os
import shutil
import subprocess
import time
from contextlib import contextmanager

import pymongo


@contextmanager
def mongo_server():
    """TEST_MONGODB_URI when it is set (CI does this), otherwise a container of our own."""
    given = os.getenv("TEST_MONGODB_URI")
    if given:
        yield given
        return
    if not shutil.which("docker"):
        raise RuntimeError("This needs Docker, or TEST_MONGODB_URI pointing at an empty MongoDB.")
    run = ["docker", "run", "-d", "--rm", "--tmpfs", "/data/db", "-p", "127.0.0.1::27017", "mongo:8"]
    container = subprocess.run(run, check=True, capture_output=True, text=True).stdout.strip()
    try:
        port = subprocess.run(
            ["docker", "port", container, "27017/tcp"], check=True, capture_output=True, text=True
        ).stdout.split(":")[-1]
        uri = f"mongodb://127.0.0.1:{port.strip()}"
        deadline = time.monotonic() + 40
        while True:
            try:
                pymongo.MongoClient(uri, serverSelectionTimeoutMS=500).admin.command("ping")
                break
            except pymongo.errors.PyMongoError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)
        yield uri
    finally:
        subprocess.run(["docker", "stop", "-t", "1", container], capture_output=True, check=False)
