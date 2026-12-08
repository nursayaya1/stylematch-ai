"""Local wardrobe, catalogue and deterministic outfit recommendations."""
import itertools
import csv
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

COLORS={'Ақ':'#f3f0e9','Қара':'#303039','Беж':'#d5bda0','Көк':'#7896bb','Қоңыр':'#8b6351','Қызғылт':'#dfa9ba','Жасыл':'#8b9b7a','Сұр':'#a7a7ae','Күлгін':'#ad96c7'}
KINDS={'top':'Үстіңгі киім','bottom':'Астыңғы киім','shoes':'Аяқкиім','dress':'Көйлек','outer':'Сырт киім','accessory':'Аксессуар'}
STYLES=['Күнделікті','Классикалық','Романтикалық','Спорттық']
SEASONS=['Барлық маусым','Көктем','Жаз','Күз','Қыс']
OCCASIONS=['Күнделікті','Оқу','Жұмыс','Серуен','Мереке']
SIZES=['XS','S','M','L','XL','XXL']

# Retail snapshot: links, prices and photo provenance are kept together.
CATALOG=json.loads((Path(__file__).parent/'shop_catalog.json').read_text(encoding='utf-8'))

def valid_product_url(url):
    parsed=urlparse(url)
    paths={'www.lamoda.kz':'/p/','www.lcwaikiki.kz':'/kk/','sportmaster.kz':'/ru/product/'}
    return parsed.scheme=='https' and parsed.hostname in paths and parsed.path.startswith(paths[parsed.hostname]) and not parsed.username and parsed.port in (None,443)


def picture_path(value, user_folder):
    if value.startswith('@assets/'):
        return str(Path(__file__).parent/value[1:])
    return str(user_folder/value) if value and not Path(value).is_absolute() else value


class Store:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,name TEXT NOT NULL,kind TEXT NOT NULL,
                  color TEXT NOT NULL,price INTEGER NOT NULL,style TEXT NOT NULL,season TEXT NOT NULL,
                  occasions TEXT NOT NULL,size TEXT NOT NULL,owned INTEGER NOT NULL DEFAULT 0,image TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1),name TEXT NOT NULL,
                  email TEXT NOT NULL,size TEXT NOT NULL,style TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS outfits(id INTEGER PRIMARY KEY,title TEXT NOT NULL,payload TEXT NOT NULL,
                  signature TEXT NOT NULL UNIQUE,created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS favorites(item_id INTEGER PRIMARY KEY);
                INSERT OR IGNORE INTO profile VALUES(1,'Аружан','','M','Күнделікті');
            ''')
            columns={r['name'] for r in db.execute('PRAGMA table_info(items)')}
            for field in ('shop','product_url','image_url','checked_at','price_note'):
                if field not in columns:db.execute(f"ALTER TABLE items ADD COLUMN {field} TEXT NOT NULL DEFAULT ''")
            if not db.execute("SELECT 1 FROM meta WHERE key='retail_catalog_v1'").fetchone():
                # Replace only the old public catalogue. Owned items and saved snapshots stay intact.
                db.execute('DELETE FROM items WHERE owned=0')
                for item in CATALOG:
                    # Do not reuse IDs if an existing wardrobe grew beyond the old catalogue.
                    item=dict(item)
                    if db.execute('SELECT 1 FROM items WHERE id=?',(item['id'],)).fetchone():item.pop('id')
                    fields=list(item)
                    db.execute('INSERT INTO items('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',[item[k] for k in fields])
                db.execute("INSERT INTO meta VALUES('retail_catalog_v1','1')")
            if not db.execute("SELECT 1 FROM meta WHERE key='retail_catalog_v2'").fetchone():
                # Match by source URL, so an existing owned ID collision is never overwritten.
                for original in CATALOG:
                    item=dict(original)
                    existing=db.execute('SELECT id FROM items WHERE owned=0 AND product_url=?',(item['product_url'],)).fetchone()
                    if existing:
                        item.pop('id'); fields=list(item)
                        db.execute('UPDATE items SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',[*[item[k] for k in fields],existing['id']])
                    else:
                        if db.execute('SELECT 1 FROM items WHERE id=?',(item['id'],)).fetchone():item.pop('id')
                        fields=list(item)
                        db.execute('INSERT INTO items('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',[item[k] for k in fields])
                db.execute("INSERT INTO meta VALUES('retail_catalog_v2','1')")

    @contextmanager
    def db(self):
        connection=sqlite3.connect(self.path); connection.row_factory=sqlite3.Row
        try:
            with connection: yield connection
        finally: connection.close()

    def profile(self):
        with self.db() as db: return dict(db.execute('SELECT * FROM profile WHERE id=1').fetchone())

    def save_profile(self,name,email,size,style):
        import re
        name=name.strip(); email=email.strip()
        if not name or len(name)>80: raise ValueError('Атыңызды енгізіңіз (80 таңбаға дейін).')
        if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise ValueError('Поштаны дұрыс енгізіңіз немесе бос қалдырыңыз.')
        if size not in SIZES or style not in STYLES: raise ValueError('Өлшем мен стильді таңдаңыз.')
        with self.db() as db: db.execute('UPDATE profile SET name=?,email=?,size=?,style=? WHERE id=1',(name,email,size,style))

    def items(self,owned=None,query='',kind='',style='',season='',max_price=None,shop='',sort='default',color=''):
        with self.db() as db: rows=[dict(r) for r in db.execute('SELECT * FROM items ORDER BY id')]
        for row in rows:
            row['image']=picture_path(row['image'],self.path.parent)
        result=[r for r in rows if (owned is None or r['owned']==owned) and (not shop or r['shop']==shop) and (not color or r['color']==color) and
            query.casefold() in r['name'].casefold() and (not kind or r['kind']==kind) and
            (not style or r['style']==style) and (not season or season=='Барлық маусым' or 'Барлық маусым' in r['season'] or season in r['season'].split(',')) and
            (max_price is None or r['price']<=max_price)]
        if sort=='price_asc':result.sort(key=lambda r:(r['price'],r['id']))
        elif sort=='price_desc':result.sort(key=lambda r:(-r['price'],r['id']))
        elif sort=='name':result.sort(key=lambda r:r['name'].casefold())
        return result

    def add_item(self,name,kind,color,style,season,size,image='',item_id=None):
        name=name.strip()
        if not name or len(name)>100: raise ValueError('Киім атауын енгізіңіз (100 таңбаға дейін).')
        if kind not in KINDS or color not in COLORS or style not in STYLES or season not in SEASONS or size not in SIZES+['Бір өлшем']:
            raise ValueError('Киім сипаттамаларын тексеріңіз.')
        if image and Path(image).resolve().is_relative_to(self.path.parent.resolve()):
            image=str(Path(image).resolve().relative_to(self.path.parent.resolve()))
        with self.db() as db:
            values=(name,kind,color,style,season,','.join(OCCASIONS),size,image)
            if item_id is not None:
                cur=db.execute('UPDATE items SET name=?,kind=?,color=?,style=?,season=?,occasions=?,size=?,image=? WHERE id=? AND owned=1',(*values,item_id))
                if cur.rowcount!=1: raise ValueError('Бұл киімді өзгерту мүмкін емес.')
                return item_id
            return db.execute('INSERT INTO items(name,kind,color,style,season,occasions,size,image,price,owned) VALUES(?,?,?,?,?,?,?,?,0,1)',values).lastrowid

    def copy_to_wardrobe(self,item_id):
        with self.db() as db:
            r=db.execute('SELECT * FROM items WHERE id=? AND owned=0',(item_id,)).fetchone()
            if not r: raise ValueError('Киім табылмады.')
            if db.execute('SELECT 1 FROM items WHERE owned=1 AND name=? AND color=?',(r['name'],r['color'])).fetchone():
                raise ValueError('Бұл киім гардеробта бар.')
            item=dict(r); item.pop('id'); item['owned']=1; item['price']=0
            item['size']='Бір өлшем' if item['kind'] in ('shoes','accessory') else self.profile()['size']
            fields=list(item)
            return db.execute('INSERT INTO items('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',[item[k] for k in fields]).lastrowid


    def remove_item(self,item_id):
        with self.db() as db:
            if db.execute('DELETE FROM items WHERE id=? AND owned=1',(item_id,)).rowcount!=1:
                raise ValueError('Тек жеке гардеробтағы киімді өшіруге болады.')

    def ensure_starter_wardrobe(self):
        with self.db() as db:
            if db.execute("SELECT 1 FROM meta WHERE key='starter_wardrobe_v1'").fetchone():return
        owned=self.items(owned=1)
        preferred=['top','bottom','shoes','outer','accessory']
        catalog=self.items(owned=0)
        candidates=[next(r for r in catalog if r['kind']==kind) for kind in preferred]+catalog
        for item in candidates:
            if len(owned)>=5:break
            if any(r['name']==item['name'] and r['color']==item['color'] for r in owned):continue
            self.copy_to_wardrobe(item['id']); owned=self.items(owned=1)
        with self.db() as db:db.execute("INSERT OR IGNORE INTO meta VALUES('starter_wardrobe_v1','1')")

    def favorite_ids(self):
        with self.db() as db:return {r[0] for r in db.execute('SELECT item_id FROM favorites')}

    def toggle_favorite(self,item_id):
        with self.db() as db:
            if not db.execute('SELECT 1 FROM items WHERE id=? AND owned=0',(item_id,)).fetchone():
                raise ValueError('Каталогтағы киім табылмады.')
            if db.execute('SELECT 1 FROM favorites WHERE item_id=?',(item_id,)).fetchone():
                db.execute('DELETE FROM favorites WHERE item_id=?',(item_id,)); return False
            db.execute('INSERT INTO favorites VALUES(?)',(item_id,)); return True

    def recommend(self,occasion,style,season,budget,source='catalog',outer=False,accessory=False,color=''):
        if occasion not in OCCASIONS or style not in STYLES or season not in SEASONS or source not in ('catalog','wardrobe','mixed'):
            raise ValueError('Ұсыныс параметрлерін тексеріңіз.')
        if not isinstance(budget,int) or budget<0: raise ValueError('Бюджет нөлден кем болмауы керек.')
        if color and color not in COLORS:raise ValueError('Түсті тізімнен таңдаңыз.')
        size=self.profile()['size']
        owned={'catalog':0,'wardrobe':1,'mixed':None}[source]
        pool=[r for r in self.items(owned=owned,season=season) if r['size'] in ('Бір өлшем','Дүкеннен тексеріңіз') or size in r['size'].split(',')]
        def score(item): return (5 if item['style']==style else 0)+(3 if occasion in item['occasions'].split(',') else 0)+(2 if item['owned'] else 0)+(4 if color and item['color']==color else 0)
        groups={kind:sorted([r for r in pool if r['kind']==kind],key=lambda r:(-score(r),r['price'],r['id']))[:14] for kind in KINDS}
        patterns=[['top','bottom','shoes'],['dress','shoes']]
        required_outer=outer or season=='Қыс'
        candidates=[]
        for pattern in patterns:
            if required_outer: pattern=pattern+['outer']
            if accessory: pattern=pattern+['accessory']
            if any(not groups[k] for k in pattern): continue
            for outfit in itertools.product(*(groups[k] for k in pattern)):
                if color and not any(i['color']==color for i in outfit):continue
                cost=sum(i['price'] for i in outfit if not i['owned'])
                if cost>budget: continue
                colors={i['color'] for i in outfit}
                accent=colors-{'Ақ','Қара','Беж','Қоңыр','Сұр'}
                harmony=6 if len(accent)<=1 else (2 if len(accent)==2 else -4)
                value=sum(score(i) for i in outfit)/len(outfit)+harmony
                candidates.append((value,cost,tuple(i['id'] for i in outfit),outfit))
        candidates.sort(key=lambda x:(-x[0],x[1],x[2]))
        results=[]
        for value,cost,ids,outfit in candidates:
            # Avoid presenting only the same clothes with a different accessory.
            core={i['id'] for i in outfit if i['kind']!='accessory'}
            if any(core==r['_core'] for r in results): continue
            matching=sum(i['style']==style for i in outfit)
            reason=f"{matching}/{len(outfit)} киім таңдалған стильге сәйкес. "
            reason+='Түстері бейтарап реңктермен үйлеседі. ' if len({i['color'] for i in outfit}-{'Ақ','Қара','Беж','Қоңыр','Сұр'})<=1 else 'Бірнеше түсті үйлесім. '
            reason+=f"Сатып алу сомасы: {cost:,} ₸."
            if color:reason+=f' Таңдалған түс акценті: {color}.'
            results.append(dict(title=f'{occasion} · {style}',items=list(outfit),total=cost,reason=reason,season=season,source=source,_core=core))
            if len(results)==3: break
        for r in results: r.pop('_core')
        return results

    def save_outfit(self,outfit):
        outfit=json.loads(json.dumps(outfit))
        for item in outfit['items']:
            if item['image'] and Path(item['image']).resolve().is_relative_to((Path(__file__).parent/'assets').resolve()):
                item['image']='@assets/'+Path(item['image']).resolve().relative_to((Path(__file__).parent/'assets').resolve()).as_posix()
            if item['image'] and Path(item['image']).resolve().is_relative_to(self.path.parent.resolve()):
                item['image']=str(Path(item['image']).resolve().relative_to(self.path.parent.resolve()))
        signature=','.join(str(i['id']) for i in sorted(outfit['items'],key=lambda x:x['id']))
        with self.db() as db:
            if db.execute('SELECT 1 FROM outfits WHERE signature=?',(signature,)).fetchone(): return False
            db.execute('INSERT INTO outfits(title,payload,signature,created_at) VALUES(?,?,?,?)',
                (outfit['title'],json.dumps(outfit,ensure_ascii=False),signature,datetime.now().isoformat(timespec='minutes')))
        return True

    def outfits(self):
        with self.db() as db:
            rows=[{**dict(r),'outfit':json.loads(r['payload'])} for r in db.execute('SELECT * FROM outfits ORDER BY id DESC')]
        for row in rows:
            for item in row['outfit']['items']:
                item['image']=picture_path(item['image'],self.path.parent)
        return rows

    def remove_outfit(self,outfit_id):
        with self.db() as db: db.execute('DELETE FROM outfits WHERE id=?',(outfit_id,))

    def wardrobe_summary(self):
        """Aggregate the current user's wardrobe, including empty categories."""
        with self.db() as db:
            counts=dict(db.execute('SELECT kind,COUNT(*) FROM items WHERE owned=1 GROUP BY kind'))
            saved=db.execute('SELECT COUNT(*) FROM outfits').fetchone()[0]
            favorites=db.execute('SELECT COUNT(*) FROM favorites').fetchone()[0]
        return {'total':sum(counts.values()), 'by_kind':{k:counts.get(k,0) for k in KINDS},
                'saved_outfits':saved, 'favorites':favorites}

    def export_wardrobe_csv(self,destination):
        """Export only owned clothing; never include credentials or local image paths."""
        destination=Path(destination)
        if destination.suffix.lower()!='.csv':
            raise ValueError('Есеп файлының кеңейтімі .csv болуы керек.')
        rows=self.items(owned=1)
        def safe(value):
            value=str(value)
            # Spreadsheet applications must interpret user text as text, not formulas.
            return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8-sig',newline='',
                    dir=destination.parent,suffix='.tmp',delete=False) as stream:
                temporary=Path(stream.name)
                writer=csv.writer(stream,delimiter=';')
                writer.writerow(['ID','Атауы','Киім түрі','Түсі','Стилі','Маусым','Өлшемі'])
                for item in rows:
                    writer.writerow([item['id'],*[safe(v) for v in (item['name'],KINDS[item['kind']],
                        item['color'],item['style'],item['season'],item['size'])]])
            os.replace(temporary,destination)
        finally:
            if temporary is not None and temporary.exists():temporary.unlink()
        return len(rows)
