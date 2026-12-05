"""`poe push` and `poe pull`: publish a sealed export folder, and fetch one back.

    poe push                          # the default location, from the report's exports
    poe push --to official            # a named location (see config/reports.toml)
    poe push --to official --versions # show the location's history
    poe push --to official --rollback v2
    poe pull --from official --to ../pulled/novi-analysis
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from ..config import CODE_DIR, PROJECT_ROOT
from .base import StorageError
from .locations import load_locations, open_for_pull, open_for_push, resolve
from .publication import history, plan_folder, publish, rollback, verify
from .pull import pull


def git_remote(code_dir: Path) -> str | None:
    """The origin URL as https, so a bootstrap can clone it without credentials."""
    done = subprocess.run(["git", "remote", "get-url", "origin"], cwd=code_dir, capture_output=True, text=True)
    url = done.stdout.strip()
    if done.returncode or not url:
        return None
    if match := re.fullmatch(r"(?:ssh://)?git@([^:/]+)[:/](.+)", url):
        url = f"https://{match.group(1)}/{match.group(2)}"
    return url


def report_settings(config: Path, report: str | None) -> tuple[str, str]:
    """The report id and its OUTPUT_DIR from the config."""
    with config.open("rb") as stream:
        reports = tomllib.load(stream).get("reports", [])
    chosen = [entry for entry in reports if report in (None, entry["id"])]
    if not chosen:
        raise StorageError(f"Unknown report: {report}")
    return chosen[0]["id"], chosen[0]["parameters"]["OUTPUT_DIR"]


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="storage", description=__doc__,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)
    root.add_argument("--config", type=Path, help="Report config (default: config/reports.toml)")
    root.add_argument("--report", help="Report id (default: the first report)")
    commands = root.add_subparsers(dest="command", required=True)
    push = commands.add_parser("push", help="Publish the exports folder, or show or change a location's history")
    push.add_argument("--from", dest="source", type=Path, help="Sealed export folder (default: the report's OUTPUT_DIR)")
    push.add_argument("--to", help="Location name, or a folder (default: [storage] default)")
    push.add_argument("--versions", action="store_true", help="List the location's publications instead of publishing")
    push.add_argument("--rollback", metavar="VERSION", help="Make the location match an earlier publication")
    push.add_argument("--verify", action="store_true", help="Check the location against its publication.json")
    push.add_argument("--allow-dirty", action="store_true", help="Publish a run made from an unclean Git tree")
    push.add_argument("--strict", action="store_true", help="Refuse if the folder holds files its manifest does not list")
    push.add_argument("--pin", action=argparse.BooleanOptionalAction, default=True,
                      help="Keep every published version from being expired by the host (default: on)")
    pulled = commands.add_parser("pull", help="Fetch a published folder, checked against its publication")
    pulled.add_argument("--from", dest="source", help="Location name, or a folder (default: [storage] default)")
    pulled.add_argument("--to", dest="destination", type=Path, required=True, help="New or empty folder to fill")
    pulled.add_argument("--version", help="An earlier publication.json version (see push --versions)")
    return root


def main(argv: list[str] | None = None, *, code_dir: Path = CODE_DIR, project_root: Path = PROJECT_ROOT) -> int:
    args = parser().parse_args(argv)
    config = args.config or code_dir / "config" / "reports.toml"
    try:
        report_id, output_dir = report_settings(config, args.report)
        locations, default = load_locations(config)
        if args.command == "pull":
            return run_pull(args, locations, default, project_root, report_id)
        return run_push(args, locations, default, project_root, report_id, output_dir, code_dir)
    except StorageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def run_push(args, locations, default, project_root, report_id, output_dir, code_dir) -> int:
    location = resolve(args.to, locations, default)
    if args.versions or args.rollback or args.verify:
        storage, label = open_for_pull(location, project_root, report_id,  # an existing publication
                                       write=bool(args.rollback))
        if args.rollback:
            undone = rollback(storage, args.rollback, pin=args.pin)
            print(f"Rolled {label} back to {args.rollback}: restored {len(undone.restored)} file(s), "
                  f"{len(undone.unchanged)} already matched.")
            if undone.orphaned:
                print(f"  left in place but no longer published: {', '.join(undone.orphaned)}")
        if args.verify:
            problems = verify(storage)
            print("OK: the location matches its publication." if not problems else "\n".join(problems))
            return 1 if problems else 0
        if args.versions:
            for row in history(storage):
                note = f"  (restored from {row['restored_from']['version']})" if row["restored_from"] else ""
                print(f"{row['version']:>5}  {row['published_at']}  {row['files']} files  "
                      f"manifest {row['manifest_sha256'][:10]}{note}")
        return 0
    source = args.source or (project_root / output_dir)
    plan_folder(source, allow_dirty=args.allow_dirty, strict=args.strict)  # refuse before creating anything
    storage, label = open_for_push(location, project_root, report_id)
    result = publish(source, storage, git_remote=git_remote(code_dir), pin=args.pin,
                     allow_dirty=args.allow_dirty, strict=args.strict)
    print(f"Published {source} to {label}: {len(result.written)} written, {len(result.unchanged)} unchanged.")
    if result.strays:
        print(f"  not published (not in the manifest): {', '.join(result.strays)}")
    if result.orphaned:
        print(f"  in the location but no longer published: {', '.join(result.orphaned)}")
    return 0


def run_pull(args, locations, default, project_root, report_id) -> int:
    storage, label = open_for_pull(resolve(args.source, locations, default), project_root, report_id)
    result = pull(storage, args.destination, version=args.version)
    print(f"Pulled {result.files} file(s) ({result.bytes:,} bytes) from {label} into {args.destination}; "
          f"every file matched its published hash.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
