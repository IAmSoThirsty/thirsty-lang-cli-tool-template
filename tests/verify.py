"""Black-box integration checks for the CLI and the installed runtime."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--runtime", required=True)
parser.add_argument("--entrypoint")
args = parser.parse_args()
project = Path(__file__).resolve().parents[1]
env = os.environ.copy()
env.pop("TL_GREET_NAME", None)
env["PYTHONDONTWRITEBYTECODE"] = "1"
if args.entrypoint:
    command = [args.entrypoint]
else:
    command = [sys.executable, "-m", "tl_cli_template"]
    env["PYTHONPATH"] = str(project / "src")

count = 0
with tempfile.TemporaryDirectory(prefix="tl cli review ") as temp:
    cwd = Path(temp)
    def invoke(parts, *, override=None, stdin=subprocess.DEVNULL):
        return subprocess.run(
            [*command, "--runtime", args.runtime, *parts], cwd=cwd,
            env={**env, **(override or {})}, stdin=stdin,
            capture_output=True, encoding="utf-8", timeout=30,
        )

    def check(label, result, code, out=None, err=None):
        assert result.returncode == code, (label, result)
        if out is not None:
            assert result.stdout == out, (label, result)
        if err is not None:
            assert err in result.stderr, (label, result)
        print("PASS", label)
        global count
        count += 1

    help_result = invoke(["--help"])
    assert "greet" in help_result.stdout and "save" in help_result.stdout
    check("HELP", help_result, 0)
    check("DEFAULT-NAME", invoke(["greet"]), 0, "Hello, world!\n")
    (cwd / "config.json").write_text('{"name":"Config"}', encoding="utf-8")
    flags = ["--config", "config.json"]
    check("CONFIG-NAME", invoke([*flags, "greet"]), 0, "Hello, Config!\n")
    check("ENV-OVERRIDES-CONFIG", invoke([*flags, "greet"], override={"TL_GREET_NAME": "Env"}), 0, "Hello, Env!\n")
    check("FLAG-OVERRIDES-ENV", invoke([*flags, "greet", "--name", "Flag"], override={"TL_GREET_NAME": "Env"}), 0, "Hello, Flag!\n")
    check("STDERR-PROGRESS", invoke(["--verbose", "greet", "--name", "🌊"]), 0, "Hello, 🌊!\n", "Running greet")
    check("UNKNOWN-FLAG", invoke(["greet", "--unknown"]), 2, "", "unrecognized arguments")
    check("BAD-NAME", invoke(["greet", "--name", "a\nb"]), 2, "", "printable characters")
    check("NONINTERACTIVE-PROMPT-REFUSED", invoke(["greet", "--prompt"]), 2, "", "interactive terminal")
    (cwd / "bad.json").write_text('{"extra":true}', encoding="utf-8")
    check("BAD-CONFIG", invoke(["--config", "bad.json", "greet"]), 1, "", "optional name")
    check("PATH-REFUSED", invoke(["save", "--file", "../escape.txt"]), 2, "", "simple, non-reserved")
    check("CREATE", invoke(["save", "--file", "greeting.txt", "--name", "First"]), 0, "Saved greeting.txt\n")
    target = cwd / "greeting.txt"
    assert target.read_bytes() == b"Hello, First!\n"
    check("REPLACE", invoke(["save", "--file", "greeting.txt", "--name", "Second"]), 0, "Saved greeting.txt\n")
    baseline = target.read_bytes()
    assert baseline == b"Hello, Second!\n"
    check("DENY-PRESERVES-EXISTING", invoke(["save", "--file", "greeting.txt", "--deny-write"]), 2, "", "governance denied")
    assert target.read_bytes() == baseline
    check("DENY-DOES-NOT-CREATE", invoke(["save", "--file", "blocked.txt", "--deny-write"]), 2, "", "governance denied")
    assert not (cwd / "blocked.txt").exists()
    assert not list(cwd.glob(".thirsty-stage-*"))
    if os.name == "posix":
        import pty
        master, slave = pty.openpty()
        try:
            os.write(master, b"Terminal\n")
            check("INTERACTIVE-PROMPT", invoke(["greet", "--prompt"], stdin=slave), 0, "Hello, Terminal!\n", "Name: ")
        finally:
            os.close(master)
            os.close(slave)
print(f"{count}/{count} checks passed")
