from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from requirement_router import _paths, agent_adapters, token_optimizer  # noqa: E402


class PosixPathsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name).resolve()
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in {
                "LOCALAPPDATA",
                "XDG_DATA_HOME",
                "UTO_DATA_DIR",
                "UTO_GENERATED_DIR",
                "ARR_HOME",
            }
        }
        self._env = mock.patch.dict(os.environ, env, clear=True)
        self._env.start()
        self._plat = mock.patch.object(sys, "platform", "linux")
        self._plat.start()
        self._home = mock.patch.object(Path, "home", return_value=self.home)
        self._home.start()

    def tearDown(self) -> None:
        self._home.stop()
        self._plat.stop()
        self._env.stop()
        self._tmp.cleanup()

    def test_data_root_defaults_to_xdg_style(self) -> None:
        self.assertEqual(_paths.data_root(), self.home / ".local" / "share")

    def test_xdg_data_home_is_honoured_only_when_absolute(self) -> None:
        os.environ["XDG_DATA_HOME"] = str(self.home / "xdg")
        self.assertEqual(_paths.data_root(), self.home / "xdg")
        os.environ["XDG_DATA_HOME"] = "relative/dir"
        self.assertEqual(_paths.data_root(), self.home / ".local" / "share")

    def test_localappdata_wins_when_set(self) -> None:
        os.environ["LOCALAPPDATA"] = str(self.home / "LA")
        self.assertEqual(_paths.data_root(), self.home / "LA")

    def test_new_location_is_used_by_default(self) -> None:
        self.assertEqual(
            agent_adapters.default_generated_dir(),
            self.home / ".local/share/UTO/generated-configs",
        )
        self.assertEqual(
            agent_adapters.history_log_path(),
            self.home / ".local/share/UTO/data/adapter-history.jsonl",
        )
        self.assertEqual(token_optimizer.data_home(), self.home / ".local/share/UTO/data")

    def test_legacy_data_keeps_being_used(self) -> None:
        legacy_cfg = self.home / "AppData/Local/UTO/generated-configs"
        legacy_cfg.mkdir(parents=True)
        legacy_log = self.home / "AppData/Local/UTO/data/adapter-history.jsonl"
        legacy_log.parent.mkdir(parents=True)
        legacy_log.write_text("{}\n", encoding="utf-8")
        # data_home() creates new data dir; journal must still resolve to legacy
        token_optimizer.data_home()
        self.assertEqual(agent_adapters.default_generated_dir(), legacy_cfg)
        self.assertEqual(agent_adapters.history_log_path(), legacy_log)

    def test_new_location_preferred_once_it_exists(self) -> None:
        (self.home / "AppData/Local/UTO/generated-configs").mkdir(parents=True)
        new_cfg = self.home / ".local/share/UTO/generated-configs"
        new_cfg.mkdir(parents=True)
        self.assertEqual(agent_adapters.default_generated_dir(), new_cfg)

    def test_overrides_still_win(self) -> None:
        os.environ["UTO_DATA_DIR"] = str(self.home / "d" / "data")
        self.assertEqual(
            agent_adapters.default_generated_dir(),
            self.home / "d" / "generated-configs",
        )
        self.assertEqual(
            agent_adapters.history_log_path(),
            self.home / "d" / "data" / "adapter-history.jsonl",
        )
        os.environ["UTO_GENERATED_DIR"] = str(self.home / "g")
        self.assertEqual(agent_adapters.default_generated_dir(), self.home / "g")


class RegistryLocationTest(unittest.TestCase):
    """APP_HOME is computed at import time, so check it in a fresh interpreter."""

    def _app_home(self, home: Path) -> str:
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"LOCALAPPDATA", "XDG_DATA_HOME", "ARR_HOME"}
        }
        env.update(HOME=str(home), USERPROFILE=str(home))
        code = (
            f"import sys; sys.path.insert(0, {str(SRC_DIR)!r}); "
            "from requirement_router import core; print(core.APP_HOME)"
        )
        out = subprocess.run(
            [sys.executable, "-c", code],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip()

    @unittest.skipIf(sys.platform == "win32", "POSIX default locations")
    def test_new_install_uses_xdg_style_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            self.assertEqual(self._app_home(home), str(home / ".local/share/AIRequirementRouter"))

    @unittest.skipIf(sys.platform == "win32", "POSIX default locations")
    def test_existing_legacy_registry_is_kept(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            legacy = home / "AppData/Local/AIRequirementRouter"
            legacy.mkdir(parents=True)
            self.assertEqual(self._app_home(home), str(legacy))


class LegacyRootTest(unittest.TestCase):
    def test_no_legacy_root_when_it_is_the_data_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            la = str(home / "AppData" / "Local")
            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.dict(os.environ, {"LOCALAPPDATA": la}),
            ):
                self.assertIsNone(_paths.legacy_root())


if __name__ == "__main__":
    unittest.main()
