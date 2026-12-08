"""Push patched zh-CN story CPKs into the offline test app on a rooted emulator.

The patch tree keeps the game's relative layout, for example
``common_lang/sd/event/11/Ver34_111010102.cpk``. Before replacing the files the
script archives the current copies to ``/data/local/tmp`` so they can be
restored. This only touches local test data; no original assets are uploaded
anywhere.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def run(args: list[str], check: bool = True, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, check=check, text=True, **kwargs)


def adb(adb_path: str, *args: str, **kwargs) -> subprocess.CompletedProcess:
    return run([adb_path, *args], **kwargs)


def shell(adb_path: str, command: str) -> str:
    return adb(adb_path, "shell", command, capture_output=True).stdout.strip()


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patch-root", type=Path, required=True,
                        help="Directory containing the patched common_lang tree")
    parser.add_argument("--package", default="com.exvius.offline.test",
                        help="Installed test package name")
    parser.add_argument("--device-root", default=None,
                        help="App files directory (default: /data/data/<package>/files)")
    parser.add_argument("--adb", default=shutil.which("adb") or "adb", help="adb executable")
    parser.add_argument("--no-backup", action="store_true",
                        help="Do not archive the current CPKs before replacing them")
    args = parser.parse_args()

    patch_root = args.patch_root.resolve()
    device_root = args.device_root or f"/data/data/{args.package}/files"
    remote_tar = "/data/local/tmp/zh_cn_story_patch.tar"
    backup_tar = "/data/local/tmp/zh_cn_story_original.tar"

    files = sorted(p for p in patch_root.rglob("*.cpk") if p.is_file())
    if not files:
        raise SystemExit(f"no CPK files under {patch_root}")

    print(f"device: {shell(args.adb, 'getprop ro.product.model') or 'unknown'}")
    if shell(args.adb, "id").startswith("uid=0"):
        print("adb is running as root")
    else:
        raise SystemExit("adb must run as root so the app data directory can be replaced")

    shutil.rmtree(Path(tempfile.gettempdir()) / "zh_cn_story_push", ignore_errors=True)
    staging = Path(tempfile.gettempdir()) / "zh_cn_story_push"
    staging.mkdir(parents=True)

    local_tar = staging / "story_patch.tar"
    with tarfile.open(local_tar, "w") as archive:
        archive.add(patch_root / "common_lang", arcname="common_lang")

    adb(args.adb, "shell", "am", "force-stop", args.package, check=False)

    if not args.no_backup:
        list_path = staging / "targets.txt"
        list_path.write_text(
            "\n".join(p.relative_to(patch_root).as_posix() for p in files) + "\n",
            encoding="utf-8", newline="\n")
        adb(args.adb, "push", str(list_path), "/data/local/tmp/zh_cn_story_targets.txt")
        shell(args.adb,
              f"cd {device_root} && tar -cf {backup_tar} -T /data/local/tmp/zh_cn_story_targets.txt")
        print(f"original CPKs archived at {backup_tar}")

    adb(args.adb, "push", str(local_tar), remote_tar)
    shell(args.adb, f"cd {device_root} && tar -xf {remote_tar}")

    uid = shell(args.adb, f"stat -c %u {device_root}")
    shell(args.adb, f"chown -R {uid}:{uid} {device_root}/common_lang")
    shell(args.adb, f"restorecon -R {device_root}/common_lang")

    print(f"extracted {len(files)} CPKs into {device_root}")
    sample = files[0]
    remote = f"{device_root}/{sample.relative_to(patch_root).as_posix()}"
    remote_md5 = shell(args.adb, f"md5sum {remote}").split()[0]
    local_md5 = md5_file(sample)
    if remote_md5 != local_md5:
        raise SystemExit(f"md5 mismatch for {sample}: {local_md5} != {remote_md5}")
    print(f"verified {sample.relative_to(patch_root)}")


if __name__ == "__main__":
    main()
