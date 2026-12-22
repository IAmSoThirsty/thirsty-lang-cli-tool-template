# Thirsty-Lang CLI Tool Template

A runnable CLI starter pinned to Thirsty-Lang 0.9.25. This template installs as `tl-cli-template` and provides the `tl-greet` command.

```sh
python -m pip install .
tl-greet --help
tl-greet greet --name Thirsty
tl-greet save --file greeting.txt --name Thirsty
tl-greet save --file greeting.txt --name Different --deny-write
```

`greet` prints `Hello, Thirsty!`. `save` creates or atomically replaces the named text file in the current directory. The final example denies the file write, exits 2, emits no stdout, and leaves the file unchanged. Save accepts only a simple non-reserved `.txt` basename.

## Adapting the template

- Add arguments or commands in the Python launcher. Python handles CLI parsing, a bounded JSON config read, prompting, validation, and starting the pinned runtime.
- Put output formatting and effects in the `.thirsty` programs. The guest constructs the greeting, writes stdout, and performs the atomic file write. A per-run TARL policy authorizes only the required imports, request fields, stdout, and when allowed, the one canonical file path. The runtime enforces the working-directory guard.
- Name precedence is explicit `--name` (or `--prompt`), then `TL_GREET_NAME`, then the explicit config file, then `world`. Config accepts only an optional string-valued `name`. Use `--config path.json` before the subcommand.
- There are no implicit prompts; `--prompt` requires a TTY. Prompts, verbose progress and diagnostics go to stderr. Stdout remains usable in a pipeline.
- This is a sample for trusted local programs, not a sandbox for untrusted code or a hosted service.

## Verification

Run `python tests/verify.py --runtime /path/to/thirsty` against a trusted 0.9.25 CLI. The receipts under `evidence/` show the Linux results against the release wheel and tagged source. POSIX interactive testing uses a pseudoterminal.

## License

Code and documentation in this repository are licensed under the [MIT License](LICENSE).
