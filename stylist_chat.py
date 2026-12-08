"""Offline conversation state and optional OpenAI Responses API adapter.

No account data, photos or API secrets are written to chat history or disk.
"""
import json
import re
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from store import COLORS,STYLES,SEASONS,OCCASIONS

DEFAULTS=dict(occasion='Күнделікті',style='Күнделікті',season='Барлық маусым',budget=100000,source='catalog',color='',outer=False,accessory=False)
ENUMS=dict(occasion=OCCASIONS,style=STYLES,season=SEASONS,source=['catalog','wardrobe','mixed'],color=['',*COLORS])

def validate_state(data,previous=None):
    state={**DEFAULTS,**(previous or {})}
    for key,choices in ENUMS.items():
        if data.get(key) in choices:state[key]=data[key]
    if type(data.get('budget')) is int and 0<=data['budget']<=1000000:state['budget']=data['budget']
    for key in ('outer','accessory'):
        if type(data.get(key)) is bool:state[key]=data[key]
    return state

def offline_reply(message,previous=None):
    state=validate_state({},previous); q=message.casefold().strip(); understood=False
    aliases={
      'occasion':{'Оқу':['оқу','сабақ','универ','учеб'],'Жұмыс':['жұмыс','офис','работ'],'Серуен':['серуен','прогул','қыдыр'],'Мереке':['мереке','той','кешке','праздник','свидан']},
      'style':{'Күнделікті':['күнделікті','повседнев','casual'],'Классикалық':['классик','іскер'],'Романтикалық':['романтик','нәзік','нежн'],'Спорттық':['спорт']},
      'season':{'Көктем':['көктем','весн'],'Жаз':['жазғы','жазға','лето','летний'],'Күз':['күз','осен'],'Қыс':['қысқы','қыста','қысқа','зим']},
      'color':{'Қызғылт':['қызғылт','розов','pink'],'Ақ':['ақ тү','ақ бол','белый','белом'],'Қара':['қара тү','қара бол','черн'],'Көк':['көк','сини','голуб'],'Беж':['беж'],'Қоңыр':['қоңыр','коричнев'],'Жасыл':['жасыл','зелен'],'Сұр':['сұр','серый'],'Күлгін':['күлгін','фиолет']}}
    for key,values in aliases.items():
        for value,words in values.items():
            if any(word in q for word in words):state[key]=value;understood=True
    for color in COLORS:
        if q==color.casefold():state['color']=color;understood=True
    if any(t in q for t in ('кез келген түс','без цвета','түсті алып','любой цвет')):state['color']='';understood=True
    amount=re.search(r'(?<!\d)(\d{1,3}(?:[ .,]\d{3})+|\d{1,7})\s*(мың|мын|тыс\.?|к\b|k\b|₸|тг|теңге|тенге)?',q)
    if amount:
        number=int(re.sub(r'\D','',amount[1]));unit=amount[2] or ''
        if unit in ('мың','мын','тыс','тыс.','к','k'):number*=1000
        if number>1000000:return state,'Бюджет шегі — 1 000 000 ₸. Осы аралықта соманы жазыңыз.',False
        state['budget']=number;understood=True
    elif any(t in q for t in ('арзан','дешев','азырақ')):state['budget']=max(0,int(state['budget']*.75));understood=True
    if any(t in q for t in ('өз гардероб','өз киім','моего гардероб')):state['source']='wardrobe';understood=True
    if any(t in q for t in ('каталог','дүкен','магазин')):state['source']='catalog';understood=True
    if any(t in q for t in ('аралас','екеуін','вместе')):state['source']='mixed';understood=True
    for key,words in [('outer',('сырт киім','пальто','куртка')),('accessory',('аксессуар','сөмке','сумк'))]:
        if any(t in q for t in words):
            state[key]=not any(t in q for t in ('қоспа','керек емес','без ','убери','алып таста'));understood=True
    if any(t in q for t in ('сәлем','привет')) and not understood:
        return state,'Сәлем! Қайда барасыз және қандай түс ұнайды? Мысалы: «Оқуға қызғылт образ, 30 мың теңгеге».',False
    if not understood and not any(t in q for t in ('образ','таңда','ұсын','подбери')):
        return state,'Мен интернетсіз көмекшімін: түс, стиль, маусым және бюджет бойынша образ таңдаймын. Мысалы, «серуенге 30 мыңға» немесе «арзанырақ» деп жазыңыз. Еркін әңгіме үшін API режимін қосуға болады.',False
    return state,f"{state['occasion']} үшін {state['style'].lower()} образ қараймын. Бюджет: {state['budget']:,} ₸. "+(f"Түс акценті: {state['color']}. " if state['color'] else '')+'Киімдер төменде көрсетіледі.',True

def online_reply(message,previous,history,api_key,model):
    if not api_key.strip() or not model.strip():raise ValueError('API кілті мен модель атауын енгізіңіз.')
    properties={k:{'type':'string','enum':v} for k,v in ENUMS.items()}
    properties.update(budget={'type':'integer','minimum':0,'maximum':1000000},outer={'type':'boolean'},accessory={'type':'boolean'})
    schema={'type':'object','properties':{'reply':{'type':'string'},'recommend':{'type':'boolean'},'state':{'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}},'required':['reply','recommend','state'],'additionalProperties':False}
    prompt='Сен StyleMatch сән көмекшісісің. Қазақша немесе пайдаланушы тілінде қысқа әрі жылы жауап бер. Нақты тауарды, бағаны не қорды ойдан шығарма. Сұранысты state арқылы белгілеп, recommend=true болса қолданба нақты каталогтан образ іздейді. Алдыңғы параметрлерді тек сұралған кезде өзгерт. Түс акценті кемінде бір киімде болады. Дене туралы бағалау жасама. Қатысы жоқ сұраққа сыпайы жауап беріп, киім таңдауға орал. Қазіргі параметрлер: '+json.dumps(previous,ensure_ascii=False)
    body={'model':model.strip(),'instructions':prompt,'input':history[-8:]+[{'role':'user','content':message}],'store':False,'max_output_tokens':1800,'text':{'format':{'type':'json_schema','name':'stylematch_reply','strict':True,'schema':schema}}}
    request=Request('https://api.openai.com/v1/responses',data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+api_key.strip(),'Content-Type':'application/json'},method='POST')
    try:
        with urlopen(request,timeout=30) as response:data=json.load(response)
    except HTTPError as e:
        messages={401:'API кілті қабылданбады.',429:'API лимиті немесе төлем балансы жеткіліксіз.',400:'Модель немесе сұраныс параметрлері қабылданбады.',404:'Модель табылмады немесе оған қолжетімділік жоқ.'}
        raise ValueError(messages.get(e.code,'API сервисі жауап бере алмады.')) from None
    except (URLError,TimeoutError,OSError):raise ValueError('API-ге қосылу мүмкін болмады. Интернетті тексеріңіз.') from None
    answer=''.join(part.get('text','') for item in data.get('output',[]) for part in item.get('content',[]) if part.get('type')=='output_text')
    try:
        parsed=json.loads(answer);state=validate_state(parsed['state'],previous)
        return state,str(parsed['reply'])[:4000],parsed.get('recommend') is True
    except (ValueError,KeyError,TypeError):raise ValueError('ЖИ жауабын өңдеу мүмкін болмады. Қайта сұрап көріңіз.') from None
