"""Windows venv python.exe has a redirector parent; measure and stop its real child."""

import subprocess

import psutil


def process_tree(process: subprocess.Popen) -> list[psutil.Process]:
    try:
        root = psutil.Process(process.pid)
        return [root, *root.children(recursive=True)]
    except psutil.NoSuchProcess:
        return []


def stop_process(process: subprocess.Popen) -> None:
    owned = process_tree(process)
    for child in reversed(owned):
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(owned, timeout=8)
    for child in alive:
        child.kill()
    psutil.wait_procs(alive, timeout=3)
    process.wait(timeout=5)
