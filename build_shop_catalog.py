"""Download missing catalogue photos without replacing the reviewed snapshot."""
import json
from pathlib import Path
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).parent
def fetch(item):
    target=ROOT/item['image'][1:]
    if target.exists():return item['id']
    target.parent.mkdir(parents=True,exist_ok=True)
    with urlopen(Request(item['image_url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response:
        data=response.read()
        if not response.headers.get('Content-Type','').startswith('image/'):raise ValueError('Not an image')
    target.write_bytes(data);return item['id']
if __name__=='__main__':
    catalog=json.loads((ROOT/'shop_catalog.json').read_text(encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,catalog))
    print('Catalogue photos ready:',len(catalog))
