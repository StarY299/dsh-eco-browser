import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bridge
import setup


class Contract(unittest.TestCase):
    def test_catalog_and_input(self):
        tools = bridge.handle({"method": "tools/list"})["tools"]
        self.assertEqual(len(tools), len(bridge.SCHEMAS))
        with self.assertRaises(ValueError):
            bridge.validate("browser_click", {"selector": "a"})
        with self.assertRaises(ValueError):
            bridge.validate("browser_eval", {"target": "1", "expression": "1+1"})
        with self.assertRaises(ValueError):
            bridge.validate("browser_click_xy", {"target": "1", "x": False, "y": 1})
        bridge.validate("browser_fill", {"selector": "input", "target": "1", "text": ""})

    def test_native_framing(self):
        obj = {"value": "中文 sample"}
        output = io.BytesIO()
        with patch("sys.stdout") as out:
            out.buffer = output
            bridge.native_write(obj)
        data = output.getvalue()
        self.assertEqual(struct.unpack("<I", data[:4])[0], len(data) - 4)
        with patch("sys.stdin") as inp:
            inp.buffer = io.BytesIO(data)
            self.assertEqual(bridge.native_read(), obj)
            self.assertIsNone(bridge.native_read())

    def test_stdio(self):
        with patch("sys.stdin") as inp, patch("sys.stdout") as out:
            inp.buffer = io.BytesIO(b'{"method":"notifications/initialized"}\n{"id":7,"method":"tools/list"}\n')
            out.buffer = io.BytesIO()
            bridge.stdio()
            self.assertEqual(json.loads(out.buffer.getvalue())["id"], 7)

    def test_install_update_remove(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "cordis.patch.yml"
            previous = "- id: existing\n  config:\n    enabled: true\n"
            file.write_text(previous, encoding="utf-8")
            section = setup.overlay(Path(directory))
            setup.desktop_patch(file, section)
            setup.desktop_patch(file, section)
            self.assertEqual(file.read_text(encoding="utf-8").count(setup.BEGIN), 1)
            setup.desktop_patch(file, None)
            self.assertEqual(file.read_text(encoding="utf-8"), previous)


if __name__ == "__main__":
    unittest.main()
