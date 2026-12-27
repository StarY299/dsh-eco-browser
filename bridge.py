"""Eco Browser. Python 3.10+, no third-party runtime dependencies."""

import json
import os
import secrets
import struct
import sys
import threading
import uuid
from multiprocessing.connection import Client, Listener
from pathlib import Path

HOST = "org.ecowork.browser"
STATE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EcoBrowser"
ENDPOINT = STATE / "active.json"
LIMIT = 1024 * 1024
PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def native_write(obj):
    data = encode(obj)
    if len(data) > LIMIT:
        raise ValueError("Message exceeds 1 MiB")
    # Chromium Native Messaging uses a little-endian length prefix on Windows.
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()


def native_read():
    header = sys.stdin.buffer.read(4)
    if not header:
        return None
    length, = struct.unpack("<I", header)
    if length > LIMIT:
        raise ValueError("Oversize message")
    return json.loads(sys.stdin.buffer.read(length))


def native():
    import msvcrt

    # Only a named pipe is exposed. A random credential belongs to this grant
    # and is never part of the Git repository, extension or MCP tool output.
    STATE.mkdir(parents=True, exist_ok=True)
    # Only one browser profile can own the active pipe. Windows releases the
    # byte-range lock automatically when a native host terminates unexpectedly.
    guard = (STATE / "grant.lock").open("a+b")
    guard.seek(0)
    try:
        msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise SystemExit("Stop the other Eco Browser session first")
    key = secrets.token_bytes(32)
    address = r"\\.\pipe\eco-browser-" + uuid.uuid4().hex
    listener = Listener(address, family="AF_PIPE", authkey=key)
    temp = STATE / (uuid.uuid4().hex + ".tmp")
    temp.write_bytes(encode({"pipe": address, "session": key.hex()}))
    os.replace(temp, ENDPOINT)
    arrived = threading.Event()
    response = None

    def serve():
        # Serialize operations from different stdio clients. IDs prevent a late
        # response to a timed-out action from satisfying the next tool call.
        nonlocal response
        while True:
            try:
                with listener.accept() as conn:
                    if not conn.poll(5):
                        continue
                    request = json.loads(conn.recv_bytes(LIMIT))
                    arrived.clear()
                    response = None
                    native_write(request)
                    if not arrived.wait(15) or response is None or response.get("id") != request["id"]:
                        raise TimeoutError("Browser action timed out or lost synchronization")
                    conn.send_bytes(encode(response))
            except (OSError, EOFError, ValueError, KeyError, ConnectionError):
                continue

    threading.Thread(target=serve, daemon=True).start()
    native_write({"ready": True})
    try:
        while (reply := native_read()) is not None:
            response = reply
            arrived.set()
    finally:
        ENDPOINT.unlink(missing_ok=True)
        listener.close()
        guard.close()


def invoke(name, args):
    try:
        ep = json.loads(ENDPOINT.read_bytes())
        if not ep["pipe"].startswith("\\\\.\\pipe\\eco-browser-"):
            raise ValueError("Invalid local pipe")
        with Client(ep["pipe"], family="AF_PIPE", authkey=bytes.fromhex(ep["session"])) as conn:
            ident = uuid.uuid4().hex
            conn.send_bytes(encode({"id": ident, "name": name, "args": args}))
            if not conn.poll(18):
                raise TimeoutError("No browser reply within 18 seconds")
            result = json.loads(conn.recv_bytes(LIMIT))
            if result.get("id") != ident:
                raise ValueError("Unexpected response")
            if "error" in result:
                raise ValueError(result["error"])
            return result["value"]
    except (OSError, EOFError) as exc:
        if name == "browser_status":
            return {"connected": False}
        raise RuntimeError("Open an HTTP(S) tab and click Share in Eco Browser. Check setup.cmd registration.") from exc


def tool(name, description, required=(), **properties):
    return {"name": "browser_" + name, "description": description, "inputSchema": {
        "type": "object", "properties": properties, "required": list(required), "additionalProperties": False}}


STRING = {"type": "string", "minLength": 1}
NUMBER = {"type": "number", "minimum": 0}
TOOLS = [
    tool("status", "Check whether a user-granted tab is available."),
    tool("ensure", "Confirm an active grant. Ask the user to connect the extension if disconnected."),
    tool("targets", "List only the shared tab. Pass its targetId as target."),
    tool("read", "Read visible text, title and URL. Optional CSS selector. Limit 40000 characters.",
         ["target"], target=STRING, selector=STRING),
    tool("eval", "Read one of the four supported page properties.",
         ["target", "expression"], target=STRING, expression={"type": "string", "enum": [
             "document.title", "location.hostname", "location.href", "document.body.innerText"]}),
    tool("click", "Click a DOM element using its CSS selector.", ["target", "selector"],
         target=STRING, selector=STRING),
    tool("click_xy", "Click at viewport CSS coordinates.", ["target", "x", "y"],
         target=STRING, x=NUMBER, y=NUMBER),
    tool("fill", "Fill an editable text input or textarea.", ["target", "selector", "text"],
         target=STRING, selector=STRING, text={"type": "string"}),
    tool("scroll", "Scroll the shared document.", ["target", "direction"], target=STRING,
         direction={"type": "string", "enum": ["top", "bottom", "up", "down"]}),
    tool("frames", "List iframe metadata on the shared page.", ["target"], target=STRING),
    tool("screenshot", "Return a visible PNG of the shared active tab.", ["target"], target=STRING),
    tool("navigate", "Navigate the shared tab. The destination needs fresh approval.",
         ["target", "url"], target=STRING, url=STRING),
    tool("new_tab", "Open an HTTP(S) tab. The user must approve it to give control.",
         ["url"], url=STRING),
    tool("close_tab", "Close the shared tab and end sharing.", ["target"], target=STRING),
]
SCHEMAS = {t["name"]: t["inputSchema"] for t in TOOLS}


def validate(name, args):
    schema = SCHEMAS[name]
    if not isinstance(args, dict) or set(args) - schema["properties"].keys():
        raise ValueError("Unexpected arguments")
    for field in schema["required"]:
        if field not in args:
            raise ValueError("Missing " + field)
    for field, value in args.items():
        rule = schema["properties"][field]
        if rule["type"] == "number":
            if type(value) not in (int, float) or not 0 <= value <= 100000:
                raise ValueError("Invalid coordinate")
        elif not isinstance(value, str) or len(value) < rule.get("minLength", 0):
            raise ValueError("Invalid " + field)
        if "enum" in rule and value not in rule["enum"]:
            raise ValueError("Unsupported " + field)


def handle(message):
    method = message["method"]
    params = message.get("params", {})
    if method == "initialize":
        version = params.get("protocolVersion")
        return {"protocolVersion": version if version in PROTOCOLS else PROTOCOLS[-1],
                "capabilities": {"tools": {}}, "serverInfo": {"name": "eco-browser", "version": "0.1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method != "tools/call":
        raise LookupError("Unknown method")
    name = params.get("name")
    args = params.get("arguments", {})
    if name not in SCHEMAS:
        raise ValueError("Unknown tool")
    try:
        validate(name, args)
        result = invoke(name, args)
        if name == "browser_screenshot":
            content = {"type": "image", "mimeType": "image/png", "data": result["png"]}
        else:
            content = {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
        return {"content": [content], "isError": False}
    except Exception as exc:
        return {"content": [{"type": "text", "text": str(exc)}], "isError": True}


def stdio():
    for line in sys.stdin.buffer:
        ident = None
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("Expected an object")
            if "id" not in msg:
                continue
            ident = msg["id"]
            payload = {"result": handle(msg)}
        except Exception as exc:
            code = -32700 if isinstance(exc, json.JSONDecodeError) else -32601 if isinstance(exc, LookupError) else -32602
            payload = {"error": {"code": code, "message": str(exc)}}
        sys.stdout.buffer.write(encode({"jsonrpc": "2.0", "id": ident, **payload}) + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    if sys.argv[1:2] == ["native"]:
        native()
    else:
        stdio()
