"""Collect verified release packs and write an ordered, streamable Exvius ZIP64 bundle."""

import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


MANIFEST = Path(__file__).resolve().parents[2] / 'data/latest.json'
ASSET = re.compile(r'https://github\.com/Elvlin/exvius-offline/releases/download/[\w.-]+/([\w.-]+\.zip)')


def select_packs(manifest, base=None):
    """Omit only a verified prefix. Later packs can intentionally overwrite earlier ones."""
    packs = manifest['packs']
    if manifest['schema'] != 1 or manifest['revision'] < 1 or not packs:
        raise ValueError('Unsupported game manifest')
    names = set()
    ids = set()
    for pack in packs:
        match = ASSET.fullmatch(pack['url'])
        if (not match or not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', pack['id'])
                or not re.fullmatch('[a-f0-9]{64}', pack['sha256'])
                or not 0 < pack['size'] < 2**31 or pack['unpackedSize'] < 1
                or match[1].lower() in names or pack['id'] in ids):
            raise ValueError(f"Invalid or duplicate pack: {pack['id']}")
        names.add(match[1].lower())
        ids.add(pack['id'])
    if base is None:
        return packs
    previous = base['packs']
    if (base['schema'] != 1 or not 0 < base['revision'] < manifest['revision']
            or not 0 < len(previous) < len(packs) or previous != packs[:len(previous)]):
        raise ValueError('The base is not a matching earlier revision. Build the full bundle instead.')
    return packs[len(previous):]


def check(source, pack, target=None):
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(1024 * 1024):
        digest.update(chunk)
        size += len(chunk)
        if target is not None:
            target.write(chunk)
    if size != pack['size'] or digest.hexdigest() != pack['sha256']:
        raise ValueError(f"Bad size or SHA-256 for {pack['id']}")


def download(pack, path):
    partial = path.with_suffix('.zip.part')
    if not partial.exists() or partial.stat().st_size < pack['size']:
        subprocess.run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                        '--retry', '4', '--connect-timeout', '30', '--speed-time', '90', '--speed-limit', '1024',
                        '--continue-at', '-', '--output', partial, pack['url']], check=True)
    with partial.open('rb') as source:
        check(source, pack)
    partial.replace(path)


def reuse_entries(archive):
    """Index a previous bundle without extracting another copy of the game."""
    entries = {}
    for info in archive.infolist():
        match = re.fullmatch(r'r[1-9][0-9]*/([a-zA-Z0-9_-]{1,80})\.zip', info.filename)
        if (not match or match[1] in entries or info.compress_type != zipfile.ZIP_STORED
                or info.compress_size != info.file_size or info.flag_bits & 9):
            raise ValueError(f'Invalid reusable entry: {info.filename}')
        entries[match[1]] = info
    return entries


def build(directory, output, revision, packs, fetch=False, reuse=None):
    directory.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    sources = [directory / pack['url'].rsplit('/', 1)[1] for pack in packs]
    if any(path.resolve() == output.resolve() for path in sources) or (reuse and reuse.resolve() == output.resolve()):
        raise ValueError('Keep the bundle separate from the input packs')
    with zipfile.ZipFile(reuse) if reuse else nullcontext() as previous:
        entries = reuse_entries(previous) if previous else {}
        inputs = []
        for path, pack in zip(sources, packs):
            entry = entries.get(pack['id'])
            if not path.exists() and entry and entry.file_size == pack['size']:
                inputs.append(entry)
                continue
            if fetch and not path.exists():
                download(pack, path)
            if path.stat().st_size != pack['size']:
                raise ValueError(f'Wrong pack size: {path}')
            inputs.append(path)
        write_bundle(output, revision, packs, inputs, previous)


def write_bundle(output, revision, packs, inputs, previous):
    # Android reads local headers in order, including on document providers without seek support.
    # A seekable output lets zipfile fill in the size and CRC without data descriptors.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        pending = Path(tmp) / 'bundle.zip'
        with zipfile.ZipFile(pending, 'w', allowZip64=True) as archive:
            for n, (item, pack) in enumerate(zip(inputs, packs), 1):
                info = zipfile.ZipInfo(f"r{revision}/{pack['id']}.zip")
                info.compress_type = zipfile.ZIP_STORED
                info.file_size = pack['size']
                print(f'{n}/{len(packs)} {info.filename}', flush=True)
                stream = item.open('rb') if isinstance(item, Path) else previous.open(item)
                with stream as source, archive.open(info, 'w') as target:
                    check(source, pack, target)
        pending.replace(output)


def verify(path, revision, packs):
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist()) != len(packs):
            raise ValueError('Unexpected pack count')
        for info, pack in zip(archive.infolist(), packs):
            if (info.filename != f"r{revision}/{pack['id']}.zip" or info.compress_type != zipfile.ZIP_STORED
                    or info.file_size != pack['size'] or info.compress_size != info.file_size or info.flag_bits & 9):
                raise ValueError(f'Invalid bundle entry: {info.filename}')
            with archive.open(info) as source:
                check(source, pack)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--packs', type=Path, help='Directory of original ZIPs named as in the release URLs')
    mode.add_argument('--verify', action='store_true', help='Verify an existing bundle without changing it')
    parser.add_argument('--download', action='store_true', help='Fetch missing original ZIPs using curl')
    parser.add_argument('--reuse-bundle', type=Path, help='Read missing original ZIPs from a prior bundle')
    parser.add_argument('--base-manifest', type=Path, help='Only include packs added since this earlier manifest')
    args = parser.parse_args()
    if args.verify and (args.download or args.reuse_bundle):
        parser.error('--download and --reuse-bundle require --packs')
    manifest = json.loads(MANIFEST.read_bytes())
    base = json.loads(args.base_manifest.read_bytes()) if args.base_manifest else None
    packs = select_packs(manifest, base)
    if args.verify:
        verify(args.bundle, manifest['revision'], packs)
    else:
        build(args.packs, args.bundle, manifest['revision'], packs, args.download, args.reuse_bundle)
    print(f'{args.bundle}: {len(packs)} verified packs, {args.bundle.stat().st_size} bytes')


if __name__ == '__main__':
    main()
