"""Chat panel. API requests run outside the GUI thread; secrets stay in memory."""
from html import escape
from PySide6.QtCore import QObject,QRunnable,QThreadPool,Signal,Slot
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,QTextBrowser,QCheckBox
from stylist_chat import DEFAULTS,offline_reply,online_reply

class ReplySignals(QObject):
    done=Signal(object)

class ReplyJob(QRunnable):
    def __init__(self,args):super().__init__();self.args=args;self.signals=ReplySignals()
    @Slot()
    def run(self):
        try:self.signals.done.emit((online_reply(*self.args),None))
        except Exception:self.signals.done.emit((None,'API жауабы алынбады. Кілтті, модельді, желі мен балансты тексеріңіз. Интернетсіз режиммен жалғастыра аласыз.'))

def init_chat(w):
    w.chat_history=[];w.chat_state=dict(DEFAULTS);w.api_key='';w.api_model='';w.api_enabled=False;w.chat_busy=False;w.chat_epoch=getattr(w,'chat_epoch',0)+1

def read_form(w):
    return dict(occasion=w.occasion.currentText(),style=w.style.currentText(),season=w.season.currentText(),budget=w.budget.value(),source=w.source.currentData(),color=w.accent.currentData(),outer=w.outer.isChecked(),accessory=w.accessory.isChecked())

def apply_state(w,state):
    w.occasion.setCurrentText(state['occasion']);w.style.setCurrentText(state['style']);w.season.setCurrentText(state['season']);w.budget.setValue(state['budget'])
    w.source.setCurrentIndex(w.source.findData(state['source']));w.accent.setCurrentIndex(w.accent.findData(state['color']));w.outer.setChecked(state['outer']);w.accessory.setChecked(state['accessory'])

def render_history(w):
    if w.page!='stylist':return
    history=w.chat_history or [{'role':'assistant','content':'Сәлем! Бүгін қандай образ құрастырамыз? Қайда баратыныңызды, түс пен бюджетіңізді жазыңыз.'}]
    html=[]
    for message in history:
        user=message['role']=='user';label='Сіз' if user else 'StyleMatch'
        html.append('<p style="background:'+('#f9cce1' if user else '#fff6fa')+';padding:10px;"><b>'+label+'</b><br>'+escape(message['content']).replace('\n','<br>')+'</p>')
    w.chat_view.setHtml(''.join(html));w.chat_view.verticalScrollBar().setValue(w.chat_view.verticalScrollBar().maximum())
    w.chat_send.setEnabled(not w.chat_busy);w.chat_input.setEnabled(not w.chat_busy)
    w.chat_mode.setText('Жауап дайындап жатыр…' if w.chat_busy else ('API арқылы ЖИ · OpenAI' if w.api_enabled else 'Интернетсіз көмекші · түс, бюджет, стиль'))

def settings(w):
    from main import text,button
    dialog=QDialog(w);dialog.setWindowTitle('ЖИ чат параметрлері');dialog.setMinimumWidth(520);box=QVBoxLayout(dialog)
    box.addWidget(text('Интернетсіз көмекші әрқашан қолжетімді. API режимі үшін өз кілтіңіз бен қолжетімді модель атауын енгізіңіз.','muted'))
    form=QFormLayout();key=QLineEdit(w.api_key);key.setEchoMode(QLineEdit.EchoMode.Password);key.setPlaceholderText('OpenAI API key');model=QLineEdit(w.api_model);model.setPlaceholderText('Аккаунтыңыздағы модель атауы')
    form.addRow('API кілті',key);form.addRow('Модель',model);box.addLayout(form)
    online=QCheckBox('API ЖИ режимін қосу');online.setChecked(w.api_enabled);box.addWidget(online)
    box.addWidget(text('Бұл режимде сұраныс мәтіні, соңғы 8 хабарлама және таңдау параметрлері OpenAI-ға жіберіледі. API ақылы болуы мүмкін. Аккаунт, гардероб фотолары жіберілмейді. Кілт дискіге сақталмайды, аккаунттан шыққанда өшеді.','muted'))
    error=text('');box.addWidget(error)
    def save():
        if online.isChecked() and (not key.text().strip() or not model.text().strip()):error.setText('Кілт пен модель атауын енгізіңіз.');return
        w.api_key=key.text().strip();w.api_model=model.text().strip();w.api_enabled=online.isChecked();dialog.accept();render_history(w)
    box.addWidget(button('Қолдану',save,True));box.addWidget(button('Жабу',dialog.reject));dialog.exec()

def submit(w,message=None):
    if w.chat_busy:return
    message=(message if message is not None else w.chat_input.text()).strip()
    if not message:return
    message=message[:2000];w.chat_state=read_form(w);history=list(w.chat_history)
    w.chat_history.append({'role':'user','content':message});w.chat_input.clear()
    epoch=w.chat_epoch
    def finish(payload):
        if not w.user or w.chat_epoch!=epoch:return
        result,error=payload;w.chat_busy=False
        if error:
            w.chat_history.append({'role':'assistant','content':error})
        else:
            state,reply,recommend=result;w.chat_state=state
            if recommend:
                rows=w.store.recommend(**state)
                if rows:reply+='\n'+str(len(rows))+' образ табылды. Ең арзаны: '+f"{min(r['total'] for r in rows):,} ₸."
                else:reply+='\nОсы шартпен толық образ табылмады. Түс, маусым не бюджет шартын өзгертіп көріңіз.'
                if w.page=='stylist':apply_state(w,state);w.generate()
            w.chat_history.append({'role':'assistant','content':reply})
        w.chat_history=w.chat_history[-20:];render_history(w)
    if w.api_enabled:
        w.chat_busy=True;job=ReplyJob((message,w.chat_state,history,w.api_key,w.api_model));job.signals.done.connect(finish);QThreadPool.globalInstance().start(job);render_history(w)
    else:finish((offline_reply(message,w.chat_state),None))

def build_chat(w,layout):
    from main import text,button,card
    frame,box=card();heading=QHBoxLayout();heading.addWidget(text('Стилистпен сөйлесейік','subtitle'),1)
    heading.addWidget(button('ЖИ баптауы',lambda:settings(w)));box.addLayout(heading)
    w.chat_mode=text('','muted');box.addWidget(w.chat_mode)
    w.chat_view=QTextBrowser();w.chat_view.setObjectName('stylist-chat');w.chat_view.setOpenExternalLinks(False);w.chat_view.setFixedHeight(165);w.chat_view.setStyleSheet('QTextBrowser{background:#fff8fb;border:1px solid #f1c8dc;border-radius:10px;padding:6px;}');box.addWidget(w.chat_view)
    row=QHBoxLayout();w.chat_input=QLineEdit();w.chat_input.setObjectName('chat-input');w.chat_input.setMaxLength(2000);w.chat_input.setPlaceholderText('Мысалы: оқуға қызғылт образ, 30 мың теңгеге…');row.addWidget(w.chat_input,1)
    w.chat_send=button('Жіберу →',lambda:submit(w),True);w.chat_send.setObjectName('chat-send');row.addWidget(w.chat_send);box.addLayout(row);w.chat_input.returnPressed.connect(lambda:submit(w))
    chips=QHBoxLayout()
    for label,prompt in [('Оқуға · 30 000 ₸','Оқуға 30 мың теңгеге образ'),('Қызғылт акцент','Қызғылт болсын'),('Арзанырақ','Арзанырақ')]:chips.addWidget(button(label,lambda p=prompt:submit(w,p)))
    def reset():
        if w.chat_busy:return
        w.chat_history=[];w.chat_state=dict(DEFAULTS);apply_state(w,w.chat_state);render_history(w)
    chips.addWidget(button('Чатты тазарту',reset));box.addLayout(chips);layout.addWidget(frame);render_history(w)
