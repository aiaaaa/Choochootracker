import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from migrate_personal_format import migrate_bytes, scan, apply, sha

def instrument(kind, signature):
    return ('# ChipNomad Instrument\r\n\r\n### Instrument 0\r\n'
            '- Name: unchanged\r\n- Type: %d\r\n- Chip data:\r\n%s\r\n' % (kind,signature)).encode()

class MigrationTests(unittest.TestCase):
    def test_old_and_stock_engine_signatures_are_unambiguous_and_idempotent(self):
        for old,new,signature in [(28,34,'- SQ80 identity: 1,0,0,64'),
                                  (30,28,'- Sound bank: local.sf2'),
                                  (31,30,'- Input source: 0'),
                                  (32,31,'- Layer: 2,0,255')]:
            with self.subTest(engine=signature):
                data=instrument(old,signature)
                output,changes=migrate_bytes(data)
                self.assertEqual(output,data.replace(('- Type: %d\r\n'%old).encode(),('- Type: %d\r\n'%new).encode()))
                self.assertEqual(len(changes),1)
                self.assertEqual(migrate_bytes(output),(output,[]))
    def test_multiple_sections_keep_fx_names_and_other_instruments(self):
        data=(instrument(28,'- SQ80 identity: 1,0,0,64') +
              b'### Instrument 1\n- Type: 30\n- Chip data:\n- Sound bank: a.sf2\n' +
              b'### Instrument 2\n- Type: 29\n- Chip data:\n- Model: 0\n' +
              b'## Phrases\n### Phrase 0\n00 C-4 00 QCF20 FPT30\n')
        output,changes=migrate_bytes(data)
        self.assertEqual(len(changes),2)
        self.assertTrue(output.endswith(b'00 C-4 00 QCF20 FPT30\n'))
        self.assertIn(b'- Type: 29\n',output)
    def test_zip_preserves_samples_paths_metadata_and_non_target_bytes(self):
        source=io.BytesIO()
        with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as z:
            z.comment=b'keep me'
            z.writestr('project.cct',instrument(28,'- SQ80 identity: 1,0,0,64'))
            z.writestr('samples/000.wav',bytes(range(256))*64)
            z.writestr('notes.txt',b'unchanged')
        output,changes=migrate_bytes(source.getvalue())
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(io.BytesIO(output)) as b:
            self.assertEqual(b.namelist(),a.namelist())
            self.assertEqual(a.comment,b.comment)
            for name in ['samples/000.wav','notes.txt']:
                self.assertEqual(a.read(name),b.read(name))
            self.assertEqual(a.infolist()[0].compress_type,b.infolist()[0].compress_type)
        self.assertTrue(changes)
        self.assertEqual(migrate_bytes(output),(output,[]))
    def test_ambiguous_or_wrong_ids_fail_closed(self):
        for data in [instrument(29,'- SQ80 identity: 1,0,0,64'),
                     instrument(28,'- SQ80 identity: 1,0,0,64\n- Sound bank: a.sf2')]:
            with self.assertRaises(ValueError):migrate_bytes(data)
    def test_apply_verifies_and_keeps_exact_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/'song.cct';original=instrument(28,'- SQ80 identity: 1,0,0,64');p.write_bytes(original)
            report=scan([p]);rollback=root/'rollback';apply(report,rollback)
            self.assertEqual((rollback/'00000.cct').read_bytes(),original)
            self.assertEqual(sha(p.read_bytes()),report['changes'][0]['after'])
            self.assertEqual(scan([p])['changes'],[])
    def test_apply_refuses_changed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/'song.cct';p.write_bytes(instrument(28,'- SQ80 identity: 1,0,0,64'))
            report=scan([p]);p.write_bytes(p.read_bytes()+b'changed')
            with self.assertRaises(ValueError):apply(report,root/'rollback')

if __name__=='__main__':unittest.main()
