"""Exercita o instalador sem instalar pacotes ou alterar o desktop."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


@unittest.skipIf(os.geteuid() == 0, "O instalador é executado como usuário comum")
class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.bin = self.folder / "tools"
        self.bin.mkdir()
        self.target = self.folder / "destination with spaces"
        self.log = self.folder / "commands.log"
        self.env = dict(os.environ, HOME=str(self.folder), TMPDIR=str(self.folder),
                        PATH=str(self.bin), INSTALL_LOG=str(self.log),
                        PAYLOAD=str(ROOT / "wallpaper"))
        # Um PATH isolado impede que pacman/sudo reais sejam invocados.
        for name in ("bash", "cat", "uname", "mktemp", "rm", "cp", "mkdir", "install", "dirname", "python3"):
            self.bin.joinpath(name).symlink_to(shutil.which(name))
        for name in ("hyprctl", "systemctl", "systemd-run", "linux-wallpaperengine"):
            self.stub(name, 'exit 0\n')
        self.stub("curl", 'printf "curl\\n" >> "$INSTALL_LOG"\ncp "$PAYLOAD" "${@: -1}"\n')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/usr/bin/env bash\nset -eu\n' + body)
        path.chmod(0o755)

    def invoke(self, *args, piped=False):
        if piped:
            command = [str(self.bin / "bash"), "-s", "--", *args]
            content = (ROOT / "install.sh").read_text()
        else:
            command = [str(self.bin / "bash"), str(ROOT / "install.sh"), *args]
            content = None
        return subprocess.run(command, input=content, env=self.env, cwd=self.folder,
                              text=True, capture_output=True, timeout=20)

    def test_local_install_and_reinstall_preserve_configuration(self):
        config = self.folder / ".config/wallpaper"
        config.mkdir(parents=True)
        config.joinpath("default").write_text("123\n")
        for _ in range(2):
            result = self.invoke("--skip-deps", "--bin-dir", str(self.target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.target.joinpath("wallpaper").read_bytes(), (ROOT / "wallpaper").read_bytes())
            self.assertTrue(os.access(self.target / "wallpaper", os.X_OK))
        self.assertEqual(config.joinpath("default").read_text(), "123\n")
        self.assertFalse(self.log.exists(), "A instalação local não deve baixar o comando")

    def test_curl_pipe_downloads_and_installs(self):
        result = self.invoke("--skip-deps", piped=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.folder.joinpath(".local/bin/wallpaper").read_bytes(), (ROOT / "wallpaper").read_bytes())
        self.assertEqual(self.log.read_text(), "curl\n")

    def test_failed_download_preserves_existing_install(self):
        self.target.mkdir()
        self.target.joinpath("wallpaper").write_text("existing")
        self.stub("curl", "exit 22\n")
        result = self.invoke("--skip-deps", "--bin-dir", str(self.target), piped=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.target.joinpath("wallpaper").read_text(), "existing")

    def test_missing_dependency_fails_before_writing(self):
        self.bin.joinpath("linux-wallpaperengine").unlink()
        result = self.invoke("--skip-deps", "--bin-dir", str(self.target))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Dependência ausente: linux-wallpaperengine", result.stderr)
        self.assertFalse(self.target.exists())

    def test_aur_helpers_install_missing_engine(self):
        self.stub("pacman", 'printf "pacman %s\\n" "$*" >> "$INSTALL_LOG"\n')
        self.stub("sudo", '"$@"\n')
        for helper in ("yay", "paru"):
            with self.subTest(helper=helper):
                self.bin.joinpath("linux-wallpaperengine").unlink()
                self.stub(helper, 'printf "%s\\n" "$*" >> "$INSTALL_LOG"\n'
                          'printf "#!/usr/bin/env bash\\nexit 0\\n" > "' + str(self.bin / "linux-wallpaperengine") + '"\n'
                          '"' + shutil.which("chmod") + '" +x "' + str(self.bin / "linux-wallpaperengine") + '"\n')
                result = self.invoke("--bin-dir", str(self.target))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("pacman -S --needed --noconfirm base-devel git", self.log.read_text())
                self.assertIn("-S --needed --noconfirm linux-wallpaperengine-git", self.log.read_text())
                self.bin.joinpath(helper).unlink()

    def test_help_and_invalid_arguments(self):
        self.assertEqual(self.invoke("--help").returncode, 0)
        self.assertNotEqual(self.invoke("--bin-dir").returncode, 0)
        self.assertNotEqual(self.invoke("--unknown").returncode, 0)

    def test_without_aur_helper_builds_as_regular_user(self):
        self.bin.joinpath("linux-wallpaperengine").unlink()
        self.stub("pacman", 'exit 0\n')
        self.stub("sudo", '"$@"\n')
        self.stub("git", 'printf "git %s\\n" "$*" >> "$INSTALL_LOG"\nmkdir -p "${@: -1}"\n')
        self.stub("makepkg", 'printf "makepkg %s\\n" "$*" >> "$INSTALL_LOG"\n'
                  'printf "#!/usr/bin/env bash\\nexit 0\\n" > "' + str(self.bin / "linux-wallpaperengine") + '"\n'
                  '"' + shutil.which("chmod") + '" +x "' + str(self.bin / "linux-wallpaperengine") + '"\n')
        result = self.invoke("--bin-dir", str(self.target))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("git clone https://aur.archlinux.org/linux-wallpaperengine-git.git", self.log.read_text())
        self.assertIn("makepkg --syncdeps --install --needed --noconfirm", self.log.read_text())
        self.assertFalse(list(self.folder.glob("tmp.*")), "Os arquivos temporários devem ser removidos")


if __name__ == "__main__":
    unittest.main()
