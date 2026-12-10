#!/usr/bin/env python3
"""Fail-closed WR30U 24.10 112M NMBM image checks; never writes a device or changes an image."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import zlib

BOARD = 'xiaomi,mi-router-wr30u-112m-nmbm'
PROFILE = 'xiaomi_mi-router-wr30u-112m-nmbm'
PARTITIONS = [
    ('bl2', 0, 0x100000),
    ('Nvram', 0x100000, 0x40000),
    ('Bdata', 0x140000, 0x40000),
    ('factory', 0x180000, 0x200000),
    ('fip', 0x380000, 0x200000),
    ('crash', 0x580000, 0x40000),
    ('crash_log', 0x5c0000, 0x40000),
    ('ubi', 0x600000, 0x7000000),
    ('KF', 0x7600000, 0x40000),
]
PARTITION_LABELS = {label.lower() for label, _, _ in PARTITIONS}


def read_fdt(blob: bytes) -> dict:
    if len(blob) < 40:
        raise ValueError('truncated FDT header')
    magic, total, off, strings, reserve, version, compat, cpu, nstrings, nstruct = struct.unpack('>10I', blob[:40])
    if magic != 0xd00dfeed or not (40 <= total <= len(blob)) or version < 17:
        raise ValueError('invalid FDT header')
    if off < 40 or strings < 40 or off + nstruct > total or strings + nstrings > total:
        raise ValueError('FDT block outside bounds')
    data = blob[off:off+nstruct]
    names = blob[strings:strings+nstrings]
    cursor = 0
    stack = []
    nodes = {}
    ended = False
    while cursor + 4 <= len(data):
        tag, = struct.unpack_from('>I', data, cursor)
        cursor += 4
        if tag == 1:
            end = data.find(b'\0', cursor)
            if end < 0:
                raise ValueError('unterminated FDT node')
            name = data[cursor:end].decode('ascii')
            cursor = (end + 4) & ~3
            stack.append(name)
            path = '/' + '/'.join(stack[1:])
            if path in nodes:
                raise ValueError('duplicate FDT node')
            nodes[path] = {}
        elif tag == 2:
            if not stack:
                raise ValueError('unbalanced FDT node')
            stack.pop()
        elif tag == 3:
            if not stack or cursor + 8 > len(data):
                raise ValueError('truncated FDT property')
            size, nameoff = struct.unpack_from('>II', data, cursor)
            cursor += 8
            end = names.find(b'\0', nameoff)
            if nameoff >= len(names) or end < 0 or cursor + size > len(data):
                raise ValueError('FDT property outside bounds')
            key = names[nameoff:end].decode('ascii')
            path = '/' + '/'.join(stack[1:])
            if key in nodes[path]:
                raise ValueError('duplicate FDT property')
            nodes[path][key] = data[cursor:cursor+size]
            cursor = (cursor + size + 3) & ~3
        elif tag == 4:
            continue
        elif tag == 9:
            if stack:
                raise ValueError('unclosed FDT node')
            ended = True
            break
        else:
            raise ValueError('invalid FDT token')
    if not ended or '/' not in nodes:
        raise ValueError('incomplete FDT')
    return nodes


def text(value: bytes) -> str:
    return value.rstrip(b'\0').decode('ascii')


def audit_fit(kernel: bytes) -> None:
    fit = read_fdt(kernel)
    config = text(fit['/configurations']['default'])
    selected = fit['/configurations/' + config]

    def checked_image(name):
        path = '/images/' + text(name)
        node = fit[path]
        data = node['data']
        hashes = [p for key, p in fit.items() if key.startswith(path + '/hash')]
        if not data or not hashes:
            raise ValueError('FIT selected image lacks data or hashes')
        for record in hashes:
            algorithm = text(record['algo'])
            if algorithm == 'crc32':
                digest = struct.pack('>I', zlib.crc32(data))
            elif algorithm in ('sha1', 'sha256'):
                digest = hashlib.new(algorithm, data).digest()
            else:
                raise ValueError('unsupported FIT hash algorithm')
            if record['value'] != digest:
                raise ValueError('FIT selected image hash mismatch')
        return node

    node = checked_image(selected['fdt'])
    if text(node['type']) != 'flat_dt' or text(node.get('compression', b'none')) != 'none':
        raise ValueError('FIT must carry an uncompressed DTB')
    dtb = read_fdt(node['data'])
    if dtb['/']['compatible'].split(b'\0')[0].decode() != BOARD:
        raise ValueError('DTB board does not match independent 112M profile')
    partitions = []
    for props in dtb.values():
        if 'label' in props and 'reg' in props and len(props['reg']) == 8:
            label = text(props['label']).lower()
            if label in PARTITION_LABELS:
                partitions.append((label, *struct.unpack('>II', props['reg'])))
                if label in ('bl2', 'factory', 'fip') and 'read-only' not in props:
                    raise ValueError('protected partition is not read-only')
    expected_partitions = [(label.lower(), offset, size) for label, offset, size in PARTITIONS]
    if sorted(partitions, key=lambda p: p[1]) != expected_partitions:
        raise ValueError('compiled DTB partition contract mismatch')
    nmbm = [p for p in dtb.values() if 'mediatek,nmbm' in p]
    if len(nmbm) != 1 or nmbm[0].get('mediatek,bmt-max-ratio') != struct.pack('>I', 1) or nmbm[0].get('mediatek,bmt-max-reserved-blocks') != struct.pack('>I', 64):
        raise ValueError('compiled DTB NMBM contract mismatch')
    image = checked_image(selected['kernel'])
    if text(image['type']) != 'kernel' or text(image['compression']) != 'lzma' or text(image['arch']) != 'arm64':
        raise ValueError('unexpected kernel FIT type/compression/architecture')


def audit_ubi(blob: bytes, eraseblock: int, page: int, capacity: int) -> list[str]:
    errors = []
    if not blob or len(blob) > capacity or len(blob) % eraseblock:
        return ['UBI size/alignment exceeds partition contract']
    for offset in range(0, len(blob), eraseblock):
        h = blob[offset:offset+64]
        if h[:4] != b'UBI#' or h[4] != 1:
            errors.append(f'invalid EC header at {offset}')
            continue
        vid, data = struct.unpack('>II', h[16:24])
        if vid != page or data != 2 * page:
            errors.append(f'UBI page/VID/data geometry mismatch at {offset}')
        if struct.unpack('>I', h[60:64])[0] != zlib.crc32(h[:60]) ^ 0xffffffff:
            errors.append(f'EC header CRC mismatch at {offset}')
        v = blob[offset+page:offset+page+64]
        if v != b'\xff' * 64 and (v[:4] != b'UBI!' or struct.unpack('>I', v[60:64])[0] != zlib.crc32(v[:60]) ^ 0xffffffff):
            errors.append(f'VID header/CRC mismatch at {offset}')
    return errors


def ubi_volume(blob: bytes, name: str) -> bytes:
    records = []
    volume_id = None
    for offset in range(0, len(blob), 131072):
        vid = blob[offset+2048:offset+2112]
        if vid[:4] != b'UBI!':
            continue
        vol, lnum = struct.unpack('>II', vid[8:16])
        data = blob[offset+4096:offset+131072]
        if vol == 0x7fffefff:
            for i in range(128):
                record = data[i*172:(i+1)*172]
                if len(record) == 172 and record[16:144].split(b'\0')[0] == name.encode():
                    if struct.unpack('>I', record[168:172])[0] != zlib.crc32(record[:168]) ^ 0xffffffff:
                        raise ValueError('volume-table CRC mismatch')
                    volume_id = i
        else:
            records.append((vol, lnum, data))
    blocks = sorted((n, d) for v, n, d in records if v == volume_id)
    if volume_id is None or not blocks or [n for n, _ in blocks] != list(range(len(blocks))):
        raise ValueError(f'missing or discontinuous UBI {name} volume')
    return b''.join(d for _, d in blocks)


def audit_rootfs_pair(factory: bytes, upgrade: bytes) -> None:
    """Compare SquashFS bytes_used, not different UBI/tar alignment padding."""
    for blob in (factory, upgrade):
        if len(blob) < 96 or blob[:4] != b'hsqs' or struct.unpack_from('<HH', blob, 28) != (4, 0):
            raise ValueError('invalid SquashFS v4 superblock')
    used = struct.unpack_from('<Q', upgrade, 40)[0]
    if used < 96 or used > len(upgrade) or used > len(factory) or struct.unpack_from('<Q', factory, 40)[0] != used:
        raise ValueError('SquashFS bytes_used outside payload bounds')
    if factory[:used] != upgrade[:used]:
        raise ValueError('factory and sysupgrade SquashFS content differs')
    if len(upgrade) - used >= 4096 or len(factory) - used >= 126976:
        raise ValueError('unexpected SquashFS alignment length')
    if set(upgrade[used:]) - {0, 255} or set(factory[used:]) - {0, 255}:
        raise ValueError('non-padding data after SquashFS bytes_used')


def audit_metadata(metadata: dict, board: str) -> list[str]:
    return [] if metadata.get('supported_devices') == [board] else ['metadata permits a foreign/stock board or omits the 112M board']


def audit_images(directory: Path, fwtool: Path) -> dict:
    errors = []
    artifacts = []
    for path in directory.iterdir():
        if path.is_file() and any(token in path.name.lower() for token in ('bl2-', 'fip-', 'preloader', 'bl31')):
            raise ValueError('bootloader artifact mixed with system firmware')

    def one(suffix):
        files = list(directory.glob('*' + PROFILE + '-' + suffix))
        if len(files) != 1:
            raise ValueError(f'exactly one {suffix} is required')
        return files[0]

    factory = one('squashfs-factory.bin')
    upgrade = one('squashfs-sysupgrade.bin')
    ubi = factory.read_bytes()
    errors += audit_ubi(ubi, 131072, 2048, 117440512)
    if errors:
        return {'errors': errors, 'artifacts': artifacts}
    with tarfile.open(upgrade, mode='r:') as archive:
        kernels = [m for m in archive.getmembers() if m.name.endswith('/kernel') and m.isfile()]
        roots = [m for m in archive.getmembers() if m.name.endswith('/root') and m.isfile()]
        if len(kernels) != 1 or len(roots) != 1 or kernels[0].name.rsplit('/', 1)[0] != roots[0].name.rsplit('/', 1)[0]:
            raise ValueError('invalid sysupgrade payload layout')
        if kernels[0].size + roots[0].size > 117440512:
            raise ValueError('sysupgrade payload exceeds UBI capacity')
        kernel = archive.extractfile(kernels[0]).read()
        rootfs = archive.extractfile(roots[0]).read()
    audit_fit(kernel)
    initramfs = one('initramfs-kernel.bin')
    audit_fit(initramfs.read_bytes())
    if ubi_volume(ubi, 'kernel')[:len(kernel)] != kernel:
        raise ValueError('factory and sysupgrade kernel do not match')
    audit_rootfs_pair(ubi_volume(ubi, 'rootfs'), rootfs)
    with tempfile.TemporaryDirectory() as temp:
        metadata = Path(temp) / 'metadata.json'
        subprocess.run([str(fwtool), '-i', str(metadata), str(upgrade)], check=True, capture_output=True)
        errors += audit_metadata(json.loads(metadata.read_text()), BOARD)
    for path in (factory, upgrade, initramfs):
        artifacts.append({'file': path.name, 'size': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    return {'errors': errors, 'artifacts': artifacts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image-dir', type=Path, required=True)
    parser.add_argument('--fwtool', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit_images(args.image_dir, args.fwtool)
    except (ValueError, KeyError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        report = {'errors': [str(error)], 'artifacts': []}
    print(json.dumps(report, indent=2))
    return 1 if report['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
