"""Malformed and mismatched firmware must fail before candidate publication."""
import importlib.util
from pathlib import Path
import struct
import unittest
import zlib
import hashlib


def fdt(props, children):
    strings = bytearray()
    def node(name, values, nested):
        encoded = name.encode() + b'\0'
        body = struct.pack('>I', 1) + encoded + b'\0' * (-len(encoded) % 4)
        for key, value in values.items():
            offset = len(strings); strings.extend(key.encode() + b'\0')
            body += struct.pack('>III', 3, len(value), offset) + value + b'\0' * (-len(value) % 4)
        for key, (values2, nested2) in nested.items(): body += node(key, values2, nested2)
        return body + struct.pack('>I', 2)
    body = node('', props, children) + struct.pack('>I', 9)
    return struct.pack('>10I', 0xd00dfeed, 56+len(body)+len(strings), 56,
                       56+len(body), 40, 17, 16, 0, len(strings), len(body)) + bytes(16) + body + strings

ROOT = Path(__file__).resolve().parents[2]


class ImageContractTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'devices/nx30pro/build/image_contract.py'
        self.assertTrue(path.exists(), 'image contract missing')
        spec = importlib.util.spec_from_file_location('nx30_images', path)
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)

    def test_selected_fit_dtb_and_kernel_integrity(self):
        partitions = {}
        for label, offset, size in [('BL2',0,0x100000),('u-boot-env',0x100000,0x80000),
                                    ('Factory',0x180000,0x200000),('FIP',0x380000,0x200000),('ubi',0x580000,0x7000000)]:
            props = {'label':label.encode()+b'\0','reg':struct.pack('>II',offset,size)}
            if label in ('BL2','Factory','FIP'): props['read-only']=b''
            partitions['partition@'+hex(offset)[2:]]=(props,{})
        dtb=fdt({'compatible':b'h3c,magic-nx30-pro-112m-nmbm\0mediatek,mt7981\0'},
                {'nand':({'mediatek,nmbm':b'', 'mediatek,bmt-max-ratio':struct.pack('>I',1),
                          'mediatek,bmt-max-reserved-blocks':struct.pack('>I',64)},partitions)})
        kernel=b'kernel-data'
        def image(kind, data, compression, arch=b'arm64\0'):
            return ({'type':kind,'compression':compression,'arch':arch,'data':data},
                    {'hash-1':({'algo':b'sha256\0','value':hashlib.sha256(data).digest()}, {})})
        images={'kernel-1':image(b'kernel\0',kernel,b'lzma\0'),
                'fdt-1':image(b'flat_dt\0',dtb,b'none\0')}
        configs=({'default':b'config-1\0'}, {'config-1':({'kernel':b'kernel-1\0','fdt':b'fdt-1\0'}, {})})
        self.m.audit_fit(fdt({}, {'images':({},images),'configurations':configs}))
        images['kernel-1'][0]['data']=b'corrupt-data'
        with self.assertRaises(ValueError):
            self.m.audit_fit(fdt({}, {'images':({},images),'configurations':configs}))

    def test_rejects_forged_or_truncated_fdt(self):
        for blob in (b'', b'\xd0\x0d\xfe\xed', bytes(64)):
            with self.assertRaises(ValueError): self.m.read_fdt(blob)

    def test_ubi_geometry_crc_and_capacity_are_checked(self):
        header = bytearray(64)
        struct.pack_into('>4sB3xQIII', header, 0, b'UBI#', 1, 0, 2048, 4096, 0)
        struct.pack_into('>I', header, 60, zlib.crc32(header[:60]) ^ 0xffffffff)
        block = bytes(header) + b'\xff' * (131072 - 64)
        self.assertEqual(self.m.audit_ubi(block, 131072, 2048, 117440512), [])
        self.assertTrue(self.m.audit_ubi(block, 131072, 4096, 117440512))
        self.assertTrue(self.m.audit_ubi(block + b'x', 131072, 2048, 117440512))
        self.assertTrue(self.m.audit_ubi(block, 131072, 2048, 65536))
        bad = bytearray(block); bad[8] ^= 1
        self.assertTrue(self.m.audit_ubi(bytes(bad), 131072, 2048, 117440512))

    def test_squashfs_payload_matches_despite_container_padding(self):
        header = bytearray(96)
        header[:4] = b'hsqs'
        struct.pack_into('<HH', header, 28, 4, 0)
        struct.pack_into('<Q', header, 40, 120)
        content = bytes(header) + b'actual-filesystem-bytes!'
        self.assertEqual(len(content), 120)
        factory = content + b'\xff' * (126976 - len(content))
        upgrade = content + b'\0' * (1024 - len(content))
        self.m.audit_rootfs_pair(factory, upgrade)
        broken = bytearray(upgrade); broken[100] ^= 1
        with self.assertRaises(ValueError): self.m.audit_rootfs_pair(factory, bytes(broken))
        with self.assertRaises(ValueError): self.m.audit_rootfs_pair(factory, upgrade[:-1] + b'x')
        with self.assertRaises(ValueError): self.m.audit_rootfs_pair(factory, upgrade[:100])

    def test_metadata_never_accepts_stock_board_alias(self):
        board = 'h3c,magic-nx30-pro-112m-nmbm'
        self.assertEqual(self.m.audit_metadata({'supported_devices': [board]}, board), [])
        for devices in ([], ['h3c,magic-nx30-pro-nmbm'], [board, 'h3c,magic-nx30-pro-nmbm']):
            self.assertTrue(self.m.audit_metadata({'supported_devices': devices}, board))
        self.assertTrue(self.m.audit_metadata({}, board))
