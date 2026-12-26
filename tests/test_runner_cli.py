import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_experiments as runner


class RunnerCliTests(unittest.TestCase):
    def test_docker_starts_desktop_and_propagates_failure(self):
        with tempfile.TemporaryDirectory(prefix="test results ") as out, \
                patch("sys.argv", ["run_experiments.py", "--mode", "docker", "--out", out,
                                   "--reps", "1", "--scenarios", "loss5", "--no-analyze"]), \
                patch("shutil.which", return_value="docker"), patch("builtins.print"), \
                patch("subprocess.run") as run, self.assertRaises(SystemExit) as exit_code:
            run.side_effect = [subprocess.CompletedProcess([], code, stdout="linux\n")
                               for code in (1, 0, 0, 0, 1)]
            runner.main()
        self.assertEqual(exit_code.exception.code, 1)
        self.assertEqual(run.call_args_list[1].args[0][:3], ["docker", "desktop", "start"])
        self.assertEqual(run.call_args_list[3].args[0][:2], ["docker", "build"])
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:3], ["docker", "run", "--rm"])
        self.assertIn(out + ":/results", cmd)
        self.assertEqual(cmd[cmd.index("--scenarios") + 1], "loss5")
        self.assertEqual(cmd[cmd.index("--reps") + 1], "1")
        self.assertIn("--no-analyze", cmd)

    def test_analysis_default_and_opt_out(self):
        result = dict(acceptance="PASS", completion_time_ms="3200", p2p_transfer_ratio=".75",
                      duplicate_ratio="0", fast_peer_share=".5", server_peak_kbps="49")
        for flags in ([], ["--no-analyze"]):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as out, \
                    patch("sys.argv", ["run_experiments.py", "--out", out, *flags]), \
                    patch("platform.platform", return_value="test"), patch("signal.signal"), patch("builtins.print"), \
                    patch.object(runner, "run_once", return_value=(result, [{"peer_id": 1}])) as trial, \
                    patch.object(runner, "analysis_python", return_value="plot-python") as setup, \
                    patch("subprocess.run") as run:
                runner.main()
                self.assertEqual(trial.call_count, 20)
                batch, = Path(out).iterdir()
                self.assertTrue((batch / "results.csv").is_file())
                self.assertTrue((batch / "clients.csv").is_file())
                if flags:
                    setup.assert_not_called()
                    run.assert_not_called()
                else:
                    run.assert_called_once_with(
                        ["plot-python", os.path.join(runner.HERE, "analyze.py"), str(batch)], check=True)

    def test_windows_first_run(self):
        env = os.path.join(runner.HERE, ".venv-analysis")
        python = os.path.join(env, "Scripts", "python.exe")
        with patch("venv.create") as create, patch("subprocess.run") as run, \
                patch("os.path.isfile", return_value=False), patch("os.name", "nt"), \
                patch("importlib.util.find_spec", return_value=None), patch("builtins.print"):
            run.return_value.returncode = 1
            self.assertEqual(runner.analysis_python(), python)
            create.assert_called_once_with(env, with_pip=True)
            run.assert_called_with([python, "-m", "pip", "install", "matplotlib"], check=True)
