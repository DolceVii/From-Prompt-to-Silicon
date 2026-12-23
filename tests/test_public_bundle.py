import hashlib
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
from nlp_agent import profile_bundle, ROOT
from nlp_upload import to_image, hex_record

class PublicBundleTests(unittest.TestCase):
    def test_application_hex_only_release_usable(self):
        for profile in ('size_compact_peer_agent_12k','pb_size_compact_peer_agent_12k'):
            manifest,path=profile_bundle(profile)
            self.assertEqual(len(to_image(path)),manifest['image_bytes'])

    def test_optional_elf_does_not_weaken_integrity_or_manifest(self):
        source=ROOT/'firmware'/'size_compact_peer_agent_12k'
        manifest=json.loads((source/'manifest.json').read_text())
        original=(source/'application.hex').read_bytes()
        with tempfile.TemporaryDirectory() as name:
            folder=pathlib.Path(name)/'firmware'/'size_compact_peer_agent_12k'
            folder.mkdir(parents=True)
            hf=folder/'application.hex';mf=folder/'manifest.json';elf=folder/'application.elf'
            def configure(data=original,meta=manifest):
                hf.write_bytes(data);mf.write_text(json.dumps(meta))
            configure()
            with patch('nlp_agent.ROOT',pathlib.Path(name)):
                self.assertEqual(profile_bundle('size_compact_peer_agent_12k')[0],manifest)
                elf.write_bytes(b'wrong debug artifact')
                with self.assertRaises(ValueError): profile_bundle('size_compact_peer_agent_12k')
                elf.unlink()
                bad=dict(manifest,elf_sha256='invalid')
                configure(meta=bad)
                with self.assertRaises(ValueError): profile_bundle('size_compact_peer_agent_12k')
                corrupt=bytearray(original);corrupt[9]=ord('F') if corrupt[9]!=ord('F') else ord('E')
                configure(bytes(corrupt))
                with self.assertRaises(ValueError): profile_bundle('size_compact_peer_agent_12k')
                # Even a modified manifest hash cannot make a corrupted Intel HEX valid.
                configure(bytes(corrupt),dict(manifest,hex_sha256=hashlib.sha256(corrupt).hexdigest()))
                with self.assertRaises(ValueError): profile_bundle('size_compact_peer_agent_12k')
                # A valid Intel HEX checksum is not enough: boot-area records are forbidden.
                lines=original.decode('ascii').splitlines()
                boundary=('\n'.join(lines[:-1]+[hex_record(0x7000,0,b'\x00'),lines[-1]])+'\n').encode()
                configure(boundary,dict(manifest,hex_sha256=hashlib.sha256(boundary).hexdigest()))
                with self.assertRaises(ValueError): profile_bundle('size_compact_peer_agent_12k')
