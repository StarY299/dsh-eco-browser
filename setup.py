"""Register Eco Browser only for the current Windows user. Keep generated paths local."""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from bridge import HOST, STATE

SOURCES = Path(__file__).resolve().parent
REGISTRY = [rf"Software\{vendor}\NativeMessagingHosts\{HOST}"
            for vendor in (r"Microsoft\Edge", r"Google\Chrome")]
BEGIN = "# BEGIN Eco Browser MCP"
END = "# END Eco Browser MCP"


def configuration(directory):
    return {"command": sys.executable, "args": ["-I", "-B", str(directory / "bridge.py")]}


def overlay(directory):
    config = configuration(directory)
    quote = lambda value: "'" + value.replace("'", "''") + "'"
    return "\n".join([
        "- insert:",
        "    - id: mcp-eco-browser",
        "      name: '@deepseek-ai/dsh-mcp-client'",
        "      config:",
        "        serverName: eco-browser",
        "        transport: stdio",
        "        command: " + quote(config["command"]),
        "        args: [" + ", ".join(map(quote, config["args"])) + "]",
    ])


def desktop_patch(file, section):
    # Only replace our own delimited block. Keep unrelated plugins and a backup.
    old = file.read_text(encoding="utf-8-sig") if file.exists() else ""
    if old.count(BEGIN) != old.count(END) or old.count(BEGIN) > 1:
        raise ValueError("Check the Eco Browser markers in " + str(file))
    rest = re.sub(r"(?ms)^# BEGIN Eco Browser MCP\n.*?^# END Eco Browser MCP\n?", "", old)
    if section and re.search(r"(?m)^\s*- id: mcp-eco-browser\s*$", rest):
        raise ValueError("An existing eco-browser entry needs manual review")
    if section:
        if rest.strip() == "[]":
            rest = ""
        new = rest.rstrip() + ("\n" if rest.strip() else "") + BEGIN + "\n" + section + "\n" + END + "\n"
    else:
        new = rest if rest.strip() else "[]\n"
    if new != old:
        if file.exists() and not file.with_suffix(".yml.before-eco").exists():
            shutil.copy2(file, file.with_suffix(".yml.before-eco"))
        temp = file.with_name(file.name + ".eco.tmp")
        temp.write_bytes(new.encode("utf-8"))
        os.replace(temp, file)


def register(directory, extension_id):
    import winreg

    manifest = directory / "host.json"
    if extension_id:
        # Use the extension ID displayed on this computer, never the author's ID.
        wrapper = directory / "native.cmd"
        command = f'@"{sys.executable}" -I -B -u "{directory / "bridge.py"}" native\r\n'
        wrapper.write_bytes(command.encode("mbcs"))
        data = {"name": HOST, "type": "stdio", "path": str(wrapper),
                "description": "Eco Browser local connector",
                "allowed_origins": [f"chrome-extension://{extension_id}/"]}
        manifest.write_text(json.dumps(data), encoding="utf-8")
    for key in REGISTRY:
        if extension_id:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
                winreg.SetValueEx(handle, "", 0, winreg.REG_SZ, str(manifest))
        else:
            try:
                if winreg.QueryValue(winreg.HKEY_CURRENT_USER, key) == str(manifest):
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
            except FileNotFoundError:
                pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("extension_id", nargs="?")
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--desktop", type=Path, help="Path to DSH desktop cordis.patch.yml")
    parser.add_argument("--register-only", action="store_true", help="Skip Desktop auto-configuration")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info < (3, 10):
        parser.error("Requires Windows and Python 3.10+")
    dsh = Path(os.environ.get("DSH_HOME") or Path.home() / ".dsh")
    patch = args.desktop or dsh / "profiles" / "desktop" / "cordis.patch.yml"
    if args.remove:
        register(STATE, None)
        if patch.is_file() and not args.register_only:
            desktop_patch(patch, None)
        print("Registration removed. Remove the extension from the browser when finished.")
        return
    ident = (args.extension_id or input("Extension ID / ID: ")).strip()
    if not re.fullmatch("[a-p]{32}", ident):
        parser.error("Copy the 32-letter extension ID from the popup")
    STATE.mkdir(parents=True, exist_ok=True)
    if SOURCES != STATE:
        shutil.copy2(SOURCES / "bridge.py", STATE / "bridge.py")
    register(STATE, ident)
    (STATE / "mcp.json").write_text(json.dumps({"mcpServers": {"eco-browser": configuration(STATE)}},
                                              indent=2), encoding="utf-8")
    section = overlay(STATE)
    (STATE / "eco-browser.patch.yml").write_text(section + "\n", encoding="utf-8")
    if not args.register_only and patch.is_file():
        desktop_patch(patch, section)
        print("DSH Desktop configured. Start a new chat and call browser_status.")
    else:
        print("Use the generated mcp.json or eco-browser.patch.yml in your client.")
    print("Local installation:", STATE)


if __name__ == "__main__":
    main()
