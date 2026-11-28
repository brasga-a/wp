import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


loader = importlib.machinery.SourceFileLoader("wallpaper", str(Path(__file__).with_name("wallpaper")))
spec = importlib.util.spec_from_loader(loader.name, loader)
wallpaper = importlib.util.module_from_spec(spec)
loader.exec_module(wallpaper)


class DefaultWallpaperTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.config = Path(self.temporary.name) / "wallpaper"
        self.items = {"123": ("Primeiro", Path("/projects/123")),
                      "456": ("Segundo", Path("/projects/456"))}
        for mock in (patch.dict(os.environ, {"XDG_CONFIG_HOME": self.temporary.name}),
                     patch.object(wallpaper, "wallpapers", return_value=(self.items, Path("/assets")))):
            mock.start()
            self.addCleanup(mock.stop)

    def invoke(self, *args):
        with patch.object(wallpaper.sys, "argv", ["wallpaper", *args]), contextlib.redirect_stdout(io.StringIO()):
            return wallpaper.main()

    def test_default_survives_and_is_restored_with_properties(self):
        self.assertEqual(self.invoke("default", "123"), 0)
        self.config.joinpath("properties.json").write_text('{"123": {"time": 0}}')
        # A temporary selection must not replace the saved startup choice.
        with patch.object(wallpaper, "apply") as apply:
            self.assertEqual(self.invoke("456"), 0)
            apply.assert_called_once_with("456", self.items, Path("/assets"))

        commands = []

        def checked(command):
            commands.append(command)
            if command[:2] == ["hyprctl", "monitors"]:
                return '[{"name":"eDP-1"},{"name":"HDMI-A-1"},{"name":"DP-1","disabled":true}]'
            return "not-found\n" if command[0] == "systemctl" else ""

        with patch.object(wallpaper, "checked", side_effect=checked), patch.object(wallpaper.shutil, "which", return_value="/bin/linux-wallpaperengine"):
            self.assertEqual(self.invoke("restore"), 0)
        launch = commands[-1]
        self.assertIn("time=0", launch)
        self.assertIn("--silent", launch)
        self.assertEqual(launch.count("/projects/123"), 2)
        self.assertNotIn("/projects/456", launch)
        self.assertNotIn("DP-1", launch)

    def test_invalid_default_preserves_previous_choice(self):
        self.invoke("default", "123")
        with self.assertRaisesRegex(RuntimeError, "não encontrado"):
            self.invoke("default", "missing")
        self.assertEqual(self.config.joinpath("default").read_text(), "123\n")

    def test_default_can_be_changed_without_a_running_session(self):
        with patch.object(wallpaper, "checked", side_effect=AssertionError("Desktop access")):
            self.invoke("default", "123")
            self.invoke("default", "456")
        with patch.object(wallpaper, "apply") as apply:
            self.invoke("restore")
            apply.assert_called_once_with("456", self.items, Path("/assets"))

    def test_restore_without_default_is_a_noop(self):
        with patch.object(wallpaper, "apply") as apply:
            self.assertEqual(self.invoke("restore"), 0)
            apply.assert_not_called()

    def test_restore_reports_removed_wallpaper_without_stopping_service(self):
        self.config.mkdir()
        self.config.joinpath("default").write_text("removed\n")
        with patch.object(wallpaper, "stop") as stop:
            with self.assertRaisesRegex(RuntimeError, "não encontrado"):
                self.invoke("restore")
            stop.assert_not_called()

    def test_usage_rejects_missing_id_and_extra_arguments(self):
        for args in ((), ("default",), ("default", "123", "456"), ("restore", "123")):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args), 2)
        self.assertEqual(self.invoke("--help"), 0)


if __name__ == "__main__":
    unittest.main()
