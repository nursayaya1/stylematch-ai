import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from store import Store,CATALOG,valid_product_url
from stylist_chat import offline_reply,online_reply,DEFAULTS

class ExpandedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.store=Store(Path(self.tmp.name)/'wardrobe.db')

    def test_multistore_filters_sort_and_color(self):
        self.assertGreaterEqual(len(CATALOG),29)
        for shop in ('Lamoda.kz','LC Waikiki','Sportmaster.kz'):
            rows=self.store.items(owned=0,shop=shop,sort='price_asc');self.assertTrue(rows)
            self.assertTrue(all(r['shop']==shop for r in rows));self.assertEqual([r['price'] for r in rows],sorted(r['price'] for r in rows))
        outfits=self.store.recommend('Оқу','Күнделікті','Көктем',30000,color='Қызғылт')
        self.assertTrue(outfits)
        for outfit in outfits:
            self.assertLessEqual(outfit['total'],30000);self.assertTrue(any(r['color']=='Қызғылт' for r in outfit['items']))
        self.assertEqual(self.store.recommend('Оқу','Күнделікті','Көктем',0,color='Қызғылт'),[])

    def test_v2_migration_preserves_favorites_owned_and_snapshots(self):
        self.store.copy_to_wardrobe(1001);self.store.toggle_favorite(1002)
        self.store.save_outfit(self.store.recommend('Оқу','Күнделікті','Көктем',100000)[0])
        before=(self.store.items(owned=1),self.store.outfits())
        with self.store.db() as db:
            db.execute("DELETE FROM meta WHERE key='retail_catalog_v2'")
            db.execute('DELETE FROM items WHERE owned=0 AND id>=2000')
            # Simulate an old user's own clothing occupying a new catalogue ID.
            db.execute('UPDATE items SET id=2001 WHERE owned=1')
        upgraded=Store(self.store.path)
        self.assertEqual(upgraded.favorite_ids(),{1002});self.assertEqual(len(upgraded.items(owned=0)),30)
        self.assertEqual(upgraded.items(owned=1)[0]['name'],before[0][0]['name']);self.assertEqual(upgraded.outfits(),before[1])
        self.assertEqual(len(Store(self.store.path).items(owned=0)),30)

    def test_conversation_context_and_budget(self):
        state,reply,show=offline_reply('Оқуға қызғылт образ, 30 мың теңгеге')
        self.assertTrue(show);self.assertEqual((state['occasion'],state['color'],state['budget']),('Оқу','Қызғылт',30000))
        state,_,_=offline_reply('арзанырақ',state);self.assertEqual(state['budget'],22500);self.assertEqual(state['color'],'Қызғылт')
        state,_,_=offline_reply('без цвета',state);self.assertEqual(state['color'],'')
        state,_,_=offline_reply('50 000 тг',state);self.assertEqual(state['budget'],50000)
        self.assertFalse(offline_reply('Сәлем')[2]);self.assertFalse(offline_reply('марс туралы айт')[2])

    def test_api_contract_and_no_profile_data(self):
        payload={'reply':'Түсті өзгерттім.','recommend':True,'state':{**DEFAULTS,'color':'Қызғылт','budget':30000}}
        response={'output':[{'content':[{'type':'output_text','text':json.dumps(payload)}]}]}
        with patch('stylist_chat.urlopen',return_value=BytesIO(json.dumps(response).encode())) as request:
            state,reply,show=online_reply('қызғылт',DEFAULTS,[],'test-key','test-model')
            body=json.loads(request.call_args.args[0].data)
            self.assertFalse(body['store']);self.assertNotIn('test-key',json.dumps(body));self.assertEqual(state['color'],'Қызғылт');self.assertTrue(show)

    def test_shop_url_allowlist(self):
        for url in ('http://www.lamoda.kz/p/a','https://www.lamoda.kz.evil.org/p/a','https://attacker@www.lamoda.kz/p/a','file:///tmp/a','https://sportmaster.kz/ru/catalog/'):
            self.assertFalse(valid_product_url(url))

if __name__=='__main__':unittest.main()
