from pathlib import Path
import tempfile
import unittest
from syslogpulse import snapshot

class SnapshotTests(unittest.TestCase):
    def test_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'source'
            source.mkdir()
            (source / 'test.log').write_bytes(b'abc')
            (source / 'link.log').symlink_to(source / 'test.log')
            data, partial = snapshot(root, '*.log')
            self.assertFalse(partial)
            self.assertEqual(len(data['source'][0]), 1)

    def test_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'source').mkdir()
            (root / 'source' / 'test.log').touch()
            _, partial = snapshot(root, '*.log', max_entries=1)
            self.assertTrue(partial)
