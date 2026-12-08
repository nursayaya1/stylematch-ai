import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from store import Store


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.store=Store(self.root/'one'/'wardrobe.db')

    def test_summary_isolated_and_updated_after_delete(self):
        other=Store(self.root/'two'/'wardrobe.db')
        self.assertEqual(self.store.wardrobe_summary()['total'],0)
        item=self.store.copy_to_wardrobe(1001); self.store.toggle_favorite(1002)
        self.store.save_outfit(self.store.recommend('Күнделікті','Күнделікті','Көктем',100000)[0])
        summary=self.store.wardrobe_summary()
        self.assertEqual((summary['total'],summary['by_kind']['top'],summary['saved_outfits'],summary['favorites']),(1,1,1,1))
        self.assertEqual(other.wardrobe_summary()['total'],0)
        self.assertEqual(other.wardrobe_summary()['saved_outfits'],0)
        self.store.remove_item(item); self.assertEqual(self.store.wardrobe_summary()['total'],0)

    def test_csv_round_trip_unicode_formula_and_private_fields(self):
        for name in ['Жылы; "жейде"\nқысқы','=1+1','  @SUM(A1)','+42','-1']:
            self.store.add_item(name,'top','Ақ','Күнделікті','Қыс','M',image='private-photo.png')
        destination=self.root/'report.csv'
        self.assertEqual(self.store.export_wardrobe_csv(destination),5)
        self.assertTrue(destination.read_bytes().startswith(b'\xef\xbb\xbf'))
        with destination.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.reader(stream,delimiter=';'))
        self.assertEqual(len(rows),6); self.assertEqual(rows[1][1],'Жылы; "жейде"\nқысқы')
        self.assertEqual(rows[2][1],"'=1+1"); self.assertTrue(all(r[1].startswith("'") for r in rows[2:]))
        self.assertNotIn('private-photo.png',destination.read_text(encoding='utf-8-sig'))
        self.assertEqual(len(rows[0]),7)

    def test_empty_export_and_failed_replace_preserves_previous_file(self):
        destination=self.root/'report.csv'; self.assertEqual(self.store.export_wardrobe_csv(destination),0)
        original=destination.read_bytes()
        with patch('store.os.replace',side_effect=PermissionError('file open')):
            with self.assertRaises(PermissionError):self.store.export_wardrobe_csv(destination)
        self.assertEqual(destination.read_bytes(),original); self.assertEqual(list(self.root.glob('*.tmp')),[])
        with self.assertRaises(ValueError):self.store.export_wardrobe_csv(self.store.path)


if __name__=='__main__':unittest.main()
