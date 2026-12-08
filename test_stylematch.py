import tempfile
import unittest
from pathlib import Path
from accounts import Accounts
from store import Store,CATALOG,valid_product_url


class StyleMatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.accounts=Accounts(self.root/'accounts.db'); self.store=Store(self.root/'user1'/'wardrobe.db')

    def test_register_login_duplicate_and_password_hash(self):
        user=self.accounts.register('Аружан','aru@example.com','Password123!','Password123!')
        self.assertEqual(self.accounts.login(' ARU@example.com ','Password123!'),user)
        with self.assertRaises(ValueError):self.accounts.register('Other','aru@example.com','Password123!','Password123!')
        with self.assertRaises(ValueError):self.accounts.login('aru@example.com','wrong')
        with self.accounts.connect() as db:stored=db.execute('SELECT password FROM users').fetchone()[0]
        self.assertNotIn('Password123!',stored)

    def test_registration_validation(self):
        for data in [('', 'aru@example.com','Password123!','Password123!'),('A','bad','Password123!','Password123!'),('A','a@b.kz','short','short'),('A','a@b.kz','Password123!','Mismatch')]:
            with self.assertRaises(ValueError):self.accounts.register(*data)

    def test_password_and_email_change(self):
        user=self.accounts.register('A','a@example.com','Password123!','Password123!')
        self.accounts.change_password(user['id'],'Password123!','Updated123!','Updated123!')
        with self.assertRaises(ValueError):self.accounts.login('a@example.com','Password123!')
        self.accounts.update(user['id'],'New','new@example.com')
        self.assertEqual(self.accounts.login('new@example.com','Updated123!')['name'],'New')

    def test_wardrobe_crud_persistence_and_catalog_protection(self):
        aid=self.store.add_item('Менің жейдем','top','Ақ','Классикалық','Жаз','M')
        self.store.add_item('Жаңа атау','top','Беж','Классикалық','Көктем','S',item_id=aid)
        reopened=Store(self.store.path); self.assertEqual(reopened.items(owned=1)[0]['name'],'Жаңа атау')
        with self.assertRaises(ValueError):reopened.remove_item(1001)
        reopened.remove_item(aid); self.assertEqual(reopened.items(owned=1),[])
        self.assertEqual(len(reopened.items(owned=0)),len(CATALOG))

    def test_catalog_copy_duplicate_and_zero_cost(self):
        self.store.copy_to_wardrobe(1001)
        self.assertEqual(self.store.items(owned=1)[0]['price'],0)
        with self.assertRaises(ValueError):self.store.copy_to_wardrobe(1001)

    def test_accounts_have_separate_wardrobes_and_saved_items(self):
        other=Store(self.root/'user2'/'wardrobe.db')
        self.store.copy_to_wardrobe(1001)
        outfit=self.store.recommend('Күнделікті','Күнделікті','Көктем',100000)[0]; self.store.save_outfit(outfit)
        self.assertEqual(other.items(owned=1),[]); self.assertEqual(other.outfits(),[])

    def test_budget_categories_size_and_season(self):
        results=self.store.recommend('Серуен','Күнделікті','Көктем',100000)
        self.assertTrue(results)
        for r in results:
            self.assertLessEqual(r['total'],100000); kinds={i['kind'] for i in r['items']}
            self.assertTrue({'dress','shoes'}<=kinds or {'top','bottom','shoes'}<=kinds)
            for i in r['items']:self.assertTrue('Көктем' in i['season'] or 'Барлық маусым' in i['season'])
        self.assertEqual(self.store.recommend('Серуен','Күнделікті','Жаз',0),[])

    def test_winter_has_outerwear_and_accessory_request(self):
        for kind in ('top','bottom','shoes','outer','accessory'): self.store.add_item(kind,kind,'Қара','Классикалық','Қыс','M')
        results=self.store.recommend('Жұмыс','Классикалық','Қыс',150000,'wardrobe',accessory=True)
        self.assertTrue(results)
        for r in results:self.assertTrue({'outer','accessory'}<={i['kind'] for i in r['items']})

    def test_wardrobe_only_and_size_filter(self):
        for item_id in (1001,1004,1005):self.store.copy_to_wardrobe(item_id)
        result=self.store.recommend('Күнделікті','Күнделікті','Көктем',0,'wardrobe')
        self.assertTrue(result); self.assertEqual(result[0]['total'],0)
        self.assertTrue(all(i['owned'] for i in result[0]['items']))
        first=self.store.items(owned=1)[0]
        self.store.add_item(first['name'],'top','Ақ','Күнделікті','Жаз','XS',item_id=first['id'])
        self.assertEqual(self.store.recommend('Күнделікті','Күнделікті','Көктем',0,'wardrobe'),[])

    def test_saved_outfits_snapshot_and_deduplication(self):
        result=self.store.recommend('Күнделікті','Күнделікті','Көктем',100000)[0]
        self.assertTrue(self.store.save_outfit(result)); self.assertFalse(self.store.save_outfit(result))
        reopened=Store(self.store.path); saved=reopened.outfits()[0]
        self.assertEqual(saved['outfit'],result); reopened.remove_outfit(saved['id']); self.assertEqual(reopened.outfits(),[])

    def test_search_and_filters(self):
        rows=self.store.items(owned=0,query='SELA',kind='bottom',max_price=25000)
        self.assertEqual(len(rows),1); self.assertEqual(rows[0]['name'],'SELA ақ джинсы')

    def test_favorites_persist_and_stay_separate_from_wardrobe(self):
        self.assertTrue(self.store.toggle_favorite(1001))
        self.assertEqual(Store(self.store.path).favorite_ids(),{1001})
        self.assertEqual(self.store.items(owned=1),[])
        other=Store(self.root/'other.db'); self.assertEqual(other.favorite_ids(),set())
        self.assertFalse(self.store.toggle_favorite(1001)); self.assertEqual(self.store.favorite_ids(),set())

    def test_retail_catalog_has_real_links_and_decodable_photos(self):
        from PySide6.QtGui import QImage
        for item in self.store.items(owned=0):
            self.assertTrue(valid_product_url(item['product_url']))
            self.assertIn(item['shop'],{'Lamoda.kz','LC Waikiki','Sportmaster.kz'})
            self.assertIn(item['checked_at'],{'2026-11-26','2026-12-08'})
            self.assertFalse(QImage(item['image']).isNull())

    def test_upgrade_preserves_owned_and_saved_records(self):
        outfit=self.store.recommend('Күнделікті','Күнделікті','Көктем',100000)[0]
        self.store.save_outfit(outfit); self.store.copy_to_wardrobe(1001)
        with self.store.db() as db:
            db.execute("DELETE FROM meta WHERE key='retail_catalog_v1'")
            db.execute("UPDATE items SET name='Old catalogue' WHERE owned=0")
        restored=Store(self.store.path)
        self.assertEqual(len(restored.items(owned=1)),1)
        self.assertEqual(len(restored.outfits()),1)
        self.assertEqual(len(restored.items(owned=0)),len(CATALOG))
        self.assertFalse(any(r['name']=='Old catalogue' for r in restored.items(owned=0)))


if __name__=='__main__':unittest.main()
