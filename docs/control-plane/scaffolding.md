# Scaffolding

Run `python -m bintu_api.control.init` from a project checkout. The command
validates the source JSON registries before creating directories or copying
files, skips existing files by default, and prints each created or skipped
path. Pass `--force` to replace existing files; no files are deleted.
