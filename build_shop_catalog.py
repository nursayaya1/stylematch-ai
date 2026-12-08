"""Rebuild a curated snapshot from the individually reviewed product pages."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen,Request

ROOT=Path(__file__).parent
rows=[
('mp002xw1j7kg','SELA MARY футболкасы','top','Қара',3820,'Күнделікті','Барлық маусым','clothes-sela-futbolka','M/P/MP002XW1J7KG_28131590_1_v3_2x.jpg'),
('rtlaeb158801','Mango CHALAPI футболкасы','top','Ақ',2890,'Күнделікті','Барлық маусым','clothes-mango-futbolka','R/T/RTLAEB158801_26133915_1_v1.jpg'),
('rtlaem296701','adidas W 3S SJ T футболкасы','top','Ақ',16800,'Спорттық','Барлық маусым','clothes-adidas-futbolka','R/T/RTLAEM296701_29487241_1_v1_2x.jpg'),
('mp002xw1nymu','SELA ақ джинсы','bottom','Ақ',21720,'Күнделікті','Көктем,Күз','clothes-sela-dzhinsy','M/P/MP002XW1NYMU_37885633_1_v1_2x.jpg'),
('rtlaex923201','adidas VL COURT BOLD кеды','shoes','Қоңыр',47500,'Спорттық','Барлық маусым','shoes-adidas-kedy','R/T/RTLAEX923201_32780438_1_v1_2x.jpg'),
('mp002xw1e2mn','SELA пальто-пиджак','outer','Сұр',24840,'Классикалық','Көктем,Күз','clothes-sela-paltopidzhak','M/P/MP002XW1E2MN_31853849_1_v2_2x.jpg'),
('mp002xw1o00j','Zarina қара көйлек','dress','Қара',11305,'Классикалық','Барлық маусым','clothes-zarina-plate','M/P/MP002XW1O00J_38035118_1_v1_2x.jpg'),
('rtlafb051301','Mango OLIVER сөмкесі','accessory','Қоңыр',25990,'Күнделікті','Барлық маусым','bags-mango-sumka','R/T/RTLAFB051301_31988857_1_v1.jpg'),
('mp002xw0g2r6','Nstc.moscow Elegance сөмкесі','accessory','Қоңыр',11830,'Классикалық','Барлық маусым','bags-nstcmoscow-sumka','M/P/MP002XW0G2R6_28640926_1_v6_2x.jpg'),
]

def fetch(pair):
    i,row=pair
    sku,name,kind,color,price,style,season,slug,photo=row
    image_url='https://a.lmcdn.ru/img600x866/'+photo
    dest=ROOT/'assets'/'products'/(sku+'.jpg'); dest.parent.mkdir(parents=True,exist_ok=True)
    with urlopen(Request(image_url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response:
        data=response.read()
        if not response.headers.get('Content-Type','').startswith('image/'):raise ValueError('Not an image: '+sku)
    dest.write_bytes(data)
    return dict(id=1001+i,name=name,kind=kind,color=color,price=price,style=style,season=season,
        occasions='Күнделікті,Оқу,Жұмыс,Серуен,Мереке',size='Дүкеннен тексеріңіз',owned=0,
        image='@assets/products/'+sku+'.jpg',shop='Lamoda.kz',product_url=f'https://www.lamoda.kz/p/{sku}/{slug}/',
        image_url=image_url,checked_at='2026-11-26',price_note='Тауар бетінде көрсетілген баға; жеңілдік пен өлшемге қарай өзгеруі мүмкін.')

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:products=list(pool.map(fetch,enumerate(rows)))
    (ROOT/'shop_catalog.json').write_text(json.dumps(products,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved',len(products),'verified product records and original product photographs.')
