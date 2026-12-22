"""Host adapter for the sample Thirsty-Lang commands."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

NAME_ENV = "TL_TEMPLATE_REQUEST_NAME"
FILE_ENV = "TL_TEMPLATE_REQUEST_FILE"
SOURCE = Path(__file__).resolve().parent
FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.txt")
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def read_config(path):
    if path is None:
        return {}
    with path.open("rb") as stream:
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError("config exceeds 8192 bytes")
    config = json.loads(raw)
    if not isinstance(config, dict) or set(config) - {"name"}:
        raise ValueError("config must be a JSON object with only an optional name")
    if "name" in config and not isinstance(config["name"], str):
        raise ValueError("config name must be a string")
    return config


def policy_text(work, filename=None, *, allow_write=True):
    rules = [
        ("import", "thirst::env"),
        ("read", f"thirst::env.get:{NAME_ENV}"),
        ("write", "stdout"),
    ]
    if filename is not None:
        rules += [("import", "thirst::fs"), ("read", f"thirst::env.get:{FILE_ENV}")]
        if allow_write:
            rules.append(("write", str(work / filename)))
    return "".join(f'when action == "{action}" and target == {json.dumps(target, ensure_ascii=False)} => ALLOW\n'
                   for action, target in rules) + "when true => DENY\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tl-greet", description="Governed Thirsty-Lang CLI starter")
    parser.add_argument("--config", type=Path, help="optional JSON configuration")
    parser.add_argument("--runtime", default="thirsty", help="trusted 0.9.25 CLI executable")
    parser.add_argument("--verbose", action="store_true", help="send progress to stderr")
    actions = parser.add_subparsers(dest="command", required=True)
    for action, summary in (("greet", "print a greeting"), ("save", "save a greeting to one named file")):
        command = actions.add_parser(action, help=summary)
        group = command.add_mutually_exclusive_group()
        group.add_argument("--name")
        group.add_argument("--prompt", action="store_true", help="read name from an interactive terminal")
        if action == "save":
            command.add_argument("--file", required=True, help="simple .txt filename in the current directory")
            command.add_argument("--deny-write", action="store_true", help="exercise the real file-denial path")
    options = parser.parse_args(argv)
    try:
        config = read_config(options.config)
        if options.prompt:
            if not sys.stdin.isatty():
                parser.error("--prompt requires an interactive terminal")
            print("Name: ", end="", flush=True, file=sys.stderr)
            name = input()
        elif options.name is not None:
            name = options.name
        else:
            name = os.environ.get("TL_GREET_NAME", config.get("name", "world"))
        if not 1 <= len(name) <= 80 or not name.isprintable() or not name.strip():
            parser.error("name must be 1–80 printable characters and cannot be blank")
        filename = getattr(options, "file", None)
        if filename and (not FILENAME.fullmatch(filename) or Path(filename).stem.upper() in RESERVED):
            parser.error("--file must be a simple, non-reserved .txt filename")
        runtime = shutil.which(options.runtime)
        if runtime is None:
            parser.error("Thirsty-Lang CLI executable not found")
        work = Path.cwd().resolve()
        guest_environment = {key: os.environ[key] for key in (
            "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE"
        ) if key in os.environ}
        guest_environment.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        version = subprocess.run([runtime, "--version"], capture_output=True, text=True,
                                 encoding="utf-8", timeout=10, env=guest_environment)
        if version.returncode != 0 or version.stdout.strip() != "Thirsty-Lang 0.9.25":
            parser.error("runtime must be Thirsty-Lang 0.9.25")
        guest_environment[NAME_ENV] = name
        if filename:
            guest_environment[FILE_ENV] = filename
        if options.verbose:
            print(f"Running {options.command} with Thirsty-Lang 0.9.25", file=sys.stderr)
        with TemporaryDirectory(prefix="tl-cli-policy-") as temporary:
            policy = Path(temporary) / "operation.tarl"
            policy.write_text(policy_text(work, filename, allow_write=not getattr(options, "deny_write", False)),
                              encoding="utf-8")
            result = subprocess.run(
                [runtime, "run", "--policy", str(policy), "--path-guard-root", str(work),
                 "--max-stdout-bytes", "1024", "--max-file-output-bytes", "1024",
                 str(SOURCE / f"{options.command}.thirsty")],
                cwd=work, env=guest_environment, timeout=20, stdin=subprocess.DEVNULL,
            )
        return result.returncode
    except (OSError, ValueError, EOFError, subprocess.TimeoutExpired) as exc:
        print(f"tl-greet: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
