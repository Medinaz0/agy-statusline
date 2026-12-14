import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import install
import statusline as sl


class StatusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="agy test ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.settings = self.home / "settings.json"
        self.data = json.loads((sl.ROOT / "demo.json").read_text())

    def render(self, data, root=sl.ROOT):
        return subprocess.check_output(
            [sys.executable, "-X", "utf8", str(root / "statusline.py")],
            input=json.dumps(data), encoding="utf-8")

    def test_sizes(self):
        for width in (20, 40, 60, 80, 100, 120):
            out = self.render(dict(self.data, terminal_width=width))
            self.assertTrue(all(sl.cells(line) < width for line in out.splitlines()))
        self.assertIn("Context N/D", self.render({}))

    def test_directory_priority(self):
        data = dict(cwd="/inicio", workspace=dict(project_dir="/proyecto",
                    current_dir="/proyecto/Mis archivos/日本語"), terminal_width=120)
        self.assertIn("/proyecto/Mis archivos/日本語", self.render(data).splitlines()[0])
        del data["workspace"]["current_dir"]
        self.assertIn("/proyecto", self.render(data).splitlines()[0])
        del data["workspace"]
        self.assertIn("/inicio", self.render(data).splitlines()[0])
        self.assertEqual(sl.working_directory({}), "")

    def test_path_suffix(self):
        self.assertEqual(sl.shorten_path("/home/user/atlas/src", 11), "…/atlas/src")
        self.assertEqual(sl.shorten_path(r"C:\My Projects\atlas\src", 11), r"…\atlas\src")
        self.assertEqual(sl.shorten_path("/長い/東京", 6), "…/東京")
        self.assertEqual(sl.shorten_path("/verylong", 5), "…long")
        self.assertEqual(sl.shorten_path("/", 4), "/")

    def test_header_space(self):
        data = dict(self.data, workspace={"current_dir": "/very-long/" * 10 + "atlas/src"})
        with patch.object(sl, "git_info", return_value="main"), patch("builtins.print") as output:
            sl.summary(data, 60, "◆ Gemini")
            line = output.call_args_list[0].args[0]
            self.assertIn("…", line)
            self.assertIn("/atlas/src", line)
            self.assertIn("main", line)
            self.assertIn("Working", line)
            self.assertLessEqual(sl.cells(line), 60)

    def test_customization(self):
        shutil.copytree(sl.ROOT / "themes", self.home / "themes")
        shutil.copy(sl.ROOT / "statusline.py", self.home)
        for theme in ("nord", "catppuccin", "tokyo-night"):
            config = dict(theme=theme, icons=False, cache=False, tokens=False,
                          cost=False, activity=False, third_party_label="Other")
            (self.home / "local.json").write_text(json.dumps(config))
            out = self.render(self.data, self.home)
            self.assertIn("Other", out)
            self.assertNotRegex(out, "Cache|Agents|724k|2.45|󰉋")
            model = json.loads((self.home / "themes" / (theme + ".json")).read_text())["model"]
            self.assertIn(";".join(map(str, bytes.fromhex(model[1:]))), out)

    def test_windows_command(self):
        exe = r"C:\Program Files\Python\python.exe"
        script = r"D:\My Projects\agy\statusline.py"
        self.assertEqual(install.windows_command(exe, script),
                         r'"C:\Program Files\Python\python.exe" -X utf8 "D:\My Projects\agy\statusline.py"')

    def test_path_with_spaces(self):
        checkout = self.home / "My Projects"
        checkout.mkdir()
        shutil.copy(sl.ROOT / "statusline.py", checkout)
        with patch.object(install, "ROOT", checkout):
            install.configure(self.home)
            command = install.load(self.settings)["statusLine"]["command"]
            output = subprocess.check_output(command, shell=True, input="{}", encoding="utf-8")
            self.assertIn("Context", output)
            install.configure(self.home, True)

    def test_restore(self):
        original = {"statusLine": {"command": "old"}, "model": "demo"}
        install.save(self.settings, original)
        install.configure(self.home)
        install.configure(self.home)
        data = install.load(self.settings)
        output = subprocess.check_output(data["statusLine"]["command"], shell=True,
                                         input="{}", encoding="utf-8")
        self.assertIn("Context", output)
        data["model"] = "new"
        install.save(self.settings, data)
        install.configure(self.home, True)
        self.assertEqual(install.load(self.settings), dict(original, model="new"))
        self.assertEqual(len(list(self.home.glob("*.bak"))), 2)

    def test_conflict(self):
        install.configure(self.home)
        install.save(self.settings, {"statusLine": "other"})
        with self.assertRaises(ValueError):
            install.configure(self.home, True)
        self.assertEqual(install.load(self.settings)["statusLine"], "other")

    def test_invalid_json(self):
        self.settings.write_text("{")
        with self.assertRaises(ValueError):
            install.configure(self.home)
        self.assertEqual(self.settings.read_text(), "{")

    @unittest.skipUnless(shutil.which("git"), "Git opcional")
    def test_git(self):
        subprocess.run(["git", "init", "-q", "-b", "demo", str(self.home)], check=True)
        (self.home / "a.txt").touch()
        self.assertIn("demo ?1", sl.git_info(str(self.home)))
