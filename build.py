"""Build a self-contained Windows x64 release ZIP from the public source tree."""

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

VERSION = "0.2.1"
PYTHON = "3.14.11"
SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
ROOT = Path(__file__).resolve().parent
FILES = ["LICENSE", "README.md", "PRIVACY.md", "AGENTS.md", "setup.cmd", "setup.py", "bridge.py",
         "extension/manifest.json", "extension/popup.js", "extension/popup.html", "extension/worker.js"]


def build():
    import json
    if json.loads((ROOT / "extension/manifest.json").read_text(encoding="utf8"))["version"] != VERSION:
        raise ValueError("Extension and package versions differ")
    url = f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip"
    with urllib.request.urlopen(url, timeout=45) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("The official embedded Python package checksum differs from the pinned version")
    output = ROOT / "dist" / f"eco-browser-mcp-windows-x64.zip"
    output.parent.mkdir(exist_ok=True)
    # Use an explicit allowlist. Local registration, browser state and Git history
    # must never enter a release, even if they exist in the build directory.
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            body = (ROOT / name).read_bytes()
            if name.endswith(".cmd"):
                body = body.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            archive.writestr(name, body)
        with zipfile.ZipFile(io.BytesIO(data)) as runtime:
            for entry in runtime.namelist():
                if Path(entry).name != entry or ":" in entry:
                    raise ValueError("Unexpected runtime archive layout")
                archive.writestr("runtime/" + entry, runtime.read(entry))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() or "runtime/LICENSE.txt" not in archive.namelist():
            raise ValueError("Runtime package or license is missing")
    print(output)
    print(hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
