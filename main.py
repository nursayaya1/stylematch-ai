import os
import sys
import sqlite3
import uuid
from pathlib import Path
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QImage, QFont,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QLabel,QPushButton,QVBoxLayout,
    QHBoxLayout,QGridLayout,QScrollArea,QLineEdit,QComboBox,QSpinBox,QCheckBox,QDialog,QFormLayout,
    QFileDialog,QMessageBox,QStackedWidget,QTableWidget,QTableWidgetItem,QHeaderView,QLayout)
from accounts import Accounts
from store import Store,COLORS,KINDS,STYLES,SEASONS,OCCASIONS,SIZES,CATALOG,valid_product_url
from art import Garment,FashionHero

ROOT=Path(__file__).resolve().parent
STYLE='''
QWidget{font-family:'Segoe UI';font-size:14px;color:#442135;background:#fff2f7;}
QLabel{background:transparent;} QLabel#title{font-size:30px;font-weight:700;} QLabel#subtitle{font-size:20px;font-weight:600;}
QLabel#muted{color:#856276;} QLabel#notice{color:#8d285e;padding:8px;background:#ffe0ed;border-radius:8px;}
QFrame#card{background:white;border:1px solid #f1c8dc;border-radius:16px;}
QFrame#sidebar{background:#ffe7f1;border-right:1px solid #f1c8dc;}
QPushButton{background:white;border:1px solid #eab5d0;border-radius:9px;padding:10px 15px;font-weight:600;}
QPushButton:hover{background:#ffe4f0;} QPushButton#primary{background:#b72b70;color:white;border:0;min-height:23px;}
QPushButton#primary:hover{background:#94205a;} QPushButton#nav{background:transparent;border:0;text-align:left;padding:14px;}
QPushButton#active{background:#fbd3e7;color:#982358;border:0;text-align:left;padding:14px;}
QLineEdit,QComboBox,QSpinBox{background:white;border:1px solid #e8bad1;border-radius:8px;padding:8px;min-height:23px;}
QLineEdit:focus{border:1px solid #b72b70;} QScrollArea{border:0;} QCheckBox{background:transparent;spacing:7px;}
QPushButton[heart="true"]{font-family:'Segoe UI Symbol';font-size:26px;color:#b72b70;padding:1px;border-radius:20px;}
QPushButton[heart="true"]:checked{background:#fbd3e7;}
QPushButton:focus{border:2px solid #b72b70;}
QTableWidget{background:white;gridline-color:#fce1ed;border:0;} QHeaderView::section{background:#fce1ed;padding:10px;border:0;}
QCheckBox::indicator{width:17px;height:17px;border:1px solid #d483ad;border-radius:4px;background:white;}
QCheckBox::indicator:checked{background:#b72b70;border:3px solid #f3b6d4;}
'''

def text(value,kind=None):
    w=QLabel(value); w.setWordWrap(True)
    if kind: w.setObjectName(kind)
    return w

def button(title,callback,primary=False):
    w=QPushButton(title); w.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:w.setObjectName('primary')
    w.clicked.connect(lambda checked=False:callback()); return w

def card():
    w=QFrame(); w.setObjectName('card'); box=QVBoxLayout(w); box.setContentsMargins(20,18,20,18); box.setSpacing(12); return w,box

def combo(values):
    w=QComboBox(); w.addItems(values); return w

def clear(layout):
    while layout.count():
        entry=layout.takeAt(0)
        if entry.widget(): entry.widget().hide(); entry.widget().deleteLater()
        if entry.layout(): clear(entry.layout())


class ItemDialog(QDialog):
    def __init__(self,window,item=None):
        super().__init__(window); self.window=window; self.item=item; self.image=item['image'] if item else ''
        self.setWindowTitle('Киімді өзгерту' if item else 'Гардеробқа киім қосу'); self.setMinimumWidth(520)
        layout=QVBoxLayout(self); layout.addWidget(text(self.windowTitle(),'subtitle')); form=QFormLayout()
        self.name=QLineEdit(item['name'] if item else ''); self.name.setMaxLength(100)
        self.kind=QComboBox()
        for key,title in KINDS.items(): self.kind.addItem(title,key)
        self.color=combo(list(COLORS)); self.style=combo(STYLES); self.season=combo(SEASONS); self.size=combo(SIZES+['Бір өлшем'])
        self.size.setCurrentText(window.store.profile()['size'])
        if item:
            self.kind.setCurrentIndex(self.kind.findData(item['kind'])); self.color.setCurrentText(item['color']); self.style.setCurrentText(item['style'])
            self.season.setCurrentText(item['season'] if item['season'] in SEASONS else 'Барлық маусым')
            self.size.setCurrentText(item['size'] if item['size'] in SIZES+['Бір өлшем'] else window.store.profile()['size'])
        for title,field in [('Атауы',self.name),('Киім түрі',self.kind),('Түсі',self.color),('Стилі',self.style),('Маусым',self.season),('Өлшемі',self.size)]: form.addRow(title,field)
        layout.addLayout(form); self.image_label=text('Сурет таңдалды' if self.image else 'Сурет қоспасаңыз, киімнің сызбасы көрсетіледі.','muted'); layout.addWidget(self.image_label)
        layout.addWidget(button('Сурет таңдау',self.choose_image)); self.error=text(''); layout.addWidget(self.error)
        layout.addWidget(button('Сақтау',self.save,True)); layout.addWidget(button('Болдырмау',self.reject))

    def choose_image(self):
        path,_=QFileDialog.getOpenFileName(self,'Киім суреті','','Суреттер (*.png *.jpg *.jpeg *.webp)')
        if path:
            image=QImage(path)
            if image.isNull(): self.error.setText('Сурет ашылмады. Басқа файлды таңдаңыз.'); return
            self.image=path; self.image_label.setText(Path(path).name)

    def save(self):
        try:
            if not self.name.text().strip(): raise ValueError('Киім атауын енгізіңіз.')
            image_path=self.image
            if image_path and not Path(image_path).resolve().is_relative_to(self.window.user_dir.resolve()):
                picture=QImage(image_path)
                if picture.isNull(): raise ValueError('Сурет ашылмады.')
                folder=self.window.user_dir/'images'; folder.mkdir(exist_ok=True)
                destination=folder/(uuid.uuid4().hex+'.png')
                picture=picture.scaled(1200,1200,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                if not picture.save(str(destination)): raise ValueError('Суретті сақтау мүмкін болмады.')
                image_path=str(destination)
            self.window.store.add_item(self.name.text(),self.kind.currentData(),self.color.currentText(),self.style.currentText(),self.season.currentText(),self.size.currentText(),image_path,self.item['id'] if self.item else None)
            self.accept()
        except (ValueError,OSError,sqlite3.Error) as error: self.error.setText(str(error))


class Window(QMainWindow):
    PAGES=[('home','Басты бет'),('catalog','Киімдер каталогы'),('wardrobe','Менің гардеробым'),('stylist','ИИ стилист'),('saved','Ұнағандар'),('reports','Гардероб есебі')]
    def __init__(self,data_dir=None):
        super().__init__(); self.data_dir=Path(data_dir or ROOT/'data'); self.accounts=Accounts(self.data_dir/'accounts.sqlite3')
        self.user=None; self.store=None; self.selected=set(); self.nav={}; self.setWindowTitle('StyleMatch AI'); self.resize(1360,920); self.setMinimumSize(1080,720)
        self.setStyleSheet(STYLE); self.stack=QStackedWidget(); self.setCentralWidget(self.stack); self.show_auth()

    def guarded(self,fn):
        try: return fn()
        except (ValueError,OSError,sqlite3.Error) as error: QMessageBox.warning(self,'Тексеру',str(error))

    def show_auth(self,register=False):
        old=self.stack.currentWidget()
        page=QWidget(); outer=QHBoxLayout(page); outer.setContentsMargins(45,40,45,40); outer.setSpacing(55)
        hero,body=card(); hero.setStyleSheet('QFrame#card{background:#fbd6e7;border:0;border-radius:24px;}')
        body.setContentsMargins(20,20,20,20); body.addWidget(text('StyleMatch AI','title'))
        body.addWidget(FashionHero(),1); outer.addWidget(hero,6)
        side=QVBoxLayout(); side.addStretch(); form=QWidget(); form.setMaximumWidth(410); fields=QVBoxLayout(form); fields.setSpacing(15)
        fields.addWidget(text('Тіркелу' if register else 'Қайта қош келдіңіз!','title'))
        fields.addWidget(text('Жеке гардеробыңыз осы жерден басталады.','muted')); self.auth_fields={}
        specs=([('name','Атыңыз')] if register else [])+[('email','Электрондық пошта'),('password','Құпиясөз')]+([('confirm','Құпиясөзді қайталау')] if register else [])
        for key,title in specs:
            fields.addWidget(text(title)); edit=QLineEdit(); edit.setPlaceholderText(title); edit.setMaxLength(128 if key in ('password','confirm') else 254)
            if key in ('password','confirm'): edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.auth_fields[key]=edit; fields.addWidget(edit)
        self.auth_error=text(''); self.auth_error.setStyleSheet('color:#b04464;'); fields.addWidget(self.auth_error)
        def submit():
            try:
                values={k:w.text() for k,w in self.auth_fields.items()}
                user=self.accounts.register(**values) if register else self.accounts.login(**values)
                self.sign_in(user)
            except (ValueError,sqlite3.Error,OSError) as error: self.auth_error.setText(str(error))
        self.auth_submit=button('Аккаунт құру' if register else 'Кіру',submit,True); fields.addWidget(self.auth_submit)
        for field in self.auth_fields.values(): field.returnPressed.connect(submit)
        fields.addWidget(button('Аккаунтым бар — кіру' if register else 'Алғаш рет келдіңіз бе? Тіркелу',lambda:self.show_auth(not register)))
        side.addWidget(form); side.addStretch(); outer.addLayout(side,4)
        self.stack.addWidget(page); self.stack.setCurrentWidget(page)
        if old:self.stack.removeWidget(old); old.deleteLater()

    def sign_in(self,user):
        from chat_ui import init_chat
        init_chat(self)
        self.user=user; self.selected=set(); self.user_dir=self.data_dir/'users'/str(user['id']); self.store=Store(self.user_dir/'wardrobe.sqlite3')
        p=self.store.profile(); self.store.save_profile(user['name'],user['email'],p['size'],p['style'])
        self.store.ensure_starter_wardrobe()
        old=self.stack.currentWidget(); page=QWidget(); outer=QHBoxLayout(page); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        sidebar=QFrame(); sidebar.setObjectName('sidebar'); sidebar.setFixedWidth(237); menu=QVBoxLayout(sidebar); menu.setContentsMargins(20,30,20,25); menu.setSpacing(8)
        logo=text('StyleMatch','title'); logo.setStyleSheet('font-size:27px;font-weight:750;color:#982358;'); menu.addWidget(logo); menu.addWidget(text('Жеке стиль көмекшісі','muted')); menu.addSpacing(30)
        self.nav={}
        for key,title in self.PAGES:
            btn=button(title,lambda k=key:self.show_page(k)); self.nav[key]=btn; menu.addWidget(btn)
        menu.addStretch(); self.user_label=text(user['name'],'subtitle'); menu.addWidget(self.user_label)
        self.nav['profile']=button('Жеке профиль',lambda:self.show_page('profile')); menu.addWidget(self.nav['profile']); menu.addWidget(button('Аккаунттан шығу',self.logout))
        outer.addWidget(sidebar); content=QVBoxLayout(); content.setContentsMargins(30,25,30,22); content.setSpacing(15)
        self.heading=text('','title'); content.addWidget(self.heading); self.notice=text('','notice'); self.notice.hide(); content.addWidget(self.notice)
        self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True); content.addWidget(self.scroll,1); outer.addLayout(content,1)
        self.stack.addWidget(page); self.stack.setCurrentWidget(page)
        if old:self.stack.removeWidget(old); old.deleteLater()
        self.show_page('home')

    def logout(self):
        from chat_ui import init_chat
        init_chat(self)
        self.user=None; self.store=None; self.selected=set(); self.show_auth()

    def tell(self,message): self.notice.setText(message); self.notice.show()

    def show_page(self,key):
        if not self.user:return
        self.page=key; self.notice.hide(); self.heading.setText(dict(self.PAGES+[('profile','Жеке профиль')])[key])
        for name,btn in self.nav.items():
            btn.setObjectName('active' if key==name else 'nav'); btn.style().unpolish(btn); btn.style().polish(btn)
        page=QWidget(); box=QVBoxLayout(page); box.setContentsMargins(0,0,12,0); box.setSpacing(18); box.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        getattr(self,'build_'+key)(box); box.addStretch(); self.scroll.setWidget(page)

    def build_home(self,layout):
        self.heading.setText('Сәлем, '+self.user['name'].split()[0]+'!')
        hero,body=card(); hero.setStyleSheet('QFrame#card{background:#fbd6e7;border:0;border-radius:20px;}')
        row=QHBoxLayout(); left=QVBoxLayout(); left.addWidget(text('Бүгін не киеміз?','title'))
        left.addWidget(text('Өзіңізге жарасатын үйлесімді\nбірнеше қадаммен таңдаңыз.','muted'))
        left.addWidget(button('Образ құрастыру  →',lambda:self.show_page('stylist'),True),0,Qt.AlignmentFlag.AlignLeft); row.addLayout(left,5)
        for item in (CATALOG[1],CATALOG[3],CATALOG[7]): row.addWidget(Garment(item,190),2)
        body.addLayout(row); layout.addWidget(hero)
        row=QHBoxLayout()
        for title,value,route in [('Гардеробтағы киім',len(self.store.items(owned=1)),'wardrobe'),('Сақталған образ',len(self.store.outfits()),'saved')]:
            frame,box=card(); line=QHBoxLayout(); line.addWidget(text(str(value),'title')); line.addWidget(text(title,'muted'),1); line.addWidget(button('Ашу →',lambda r=route:self.show_page(r))); box.addLayout(line); row.addWidget(frame)
        layout.addLayout(row)
        header=QHBoxLayout(); header.addWidget(text('Күнделікті таңдаулар','subtitle'),1); header.addWidget(button('Барлық киімдер',lambda:self.show_page('catalog'))); layout.addLayout(header)
        row=QHBoxLayout()
        for item in self.store.items(owned=0)[:3]: row.addWidget(self.item_card(item,compact=True))
        layout.addLayout(row)

    def item_card(self,item,compact=False):
        frame,box=card(); header=QHBoxLayout(); header.addWidget(text(item['name'],'subtitle'),1); box.addLayout(header); box.addWidget(Garment(item,190 if compact else 230))
        box.addWidget(text(item['color']+' · '+item['style'],'muted'))
        box.addWidget(text('Менің гардеробым' if item['owned'] else f"{item['price']:,} ₸"))
        if item['owned']:
            row=QHBoxLayout(); row.addWidget(button('Өзгерту',lambda:self.edit_item(item))); row.addWidget(button('Өшіру',lambda:self.delete_item(item))); box.addLayout(row)
        else:
            box.addWidget(text(item.get('shop',''),'muted'))
            box.addWidget(button('Сатып алу',lambda:self.shop_dialog(item),True))
            box.addWidget(button('Толығырақ',lambda:self.details(item)))
            favorite=button('♥' if item['id'] in self.store.favorite_ids() else '♡',lambda:None)
            favorite.setProperty('heart',True); favorite.setCheckable(True); favorite.setChecked(item['id'] in self.store.favorite_ids()); favorite.setFixedSize(42,42)
            favorite.setAccessibleName('Таңдаулылар: '+item['name']); favorite.setToolTip('Ұнағандарға қосу / алып тастау')
            favorite.setObjectName('favorite-'+str(item['id']))
            def like():
                liked=self.store.toggle_favorite(item['id'])
                favorite.setText('♥' if liked else '♡'); favorite.setChecked(liked)
                self.tell('Ұнағандар → Киімдер бөліміне сақталды.' if liked else 'Ұнағандардан алынды.')
            favorite.clicked.connect(lambda:self.guarded(like)); header.addWidget(favorite)
            own=button('Менде бар — гардеробқа қосу',lambda:None)
            own.setObjectName('wardrobe-'+str(item['id']))
            def add_owned():
                exists=any(r['name']==item['name'] and r['color']==item['color'] for r in self.store.items(owned=1))
                if not exists:self.store.copy_to_wardrobe(item['id'])
                own.setText('Гардеробқа қосылды'); own.setEnabled(False)
                self.tell('«Менің гардеробым» бөлімін ашыңыз — киім сонда сақталды.')
            own.clicked.connect(lambda:self.guarded(add_owned)); box.addWidget(own)
            if not compact:
                check=QCheckBox('Салыстыру'); check.setChecked(item['id'] in self.selected)
                def toggle(checked):
                    if checked and len(self.selected)>=3:
                        check.blockSignals(True); check.setChecked(False); check.blockSignals(False); self.tell('Салыстыруға ең көбі 3 киім таңдаңыз.'); return
                    if checked:self.selected.add(item['id'])
                    else:self.selected.discard(item['id'])
                    self.compare_button.setText(f'Салыстыру ({len(self.selected)})')
                check.toggled.connect(toggle); box.addWidget(check)
        return frame

    def details(self,item):
        dialog=QDialog(self); dialog.setWindowTitle(item['name']); dialog.resize(470,570); box=QVBoxLayout(dialog)
        box.addWidget(Garment(item,250)); box.addWidget(text(item['name'],'title'))
        box.addWidget(text(f"{item['price']:,} ₸ · {item['color']}\n{item['style']} · {item['season']}\nӨлшемдер: {item['size']}"))
        box.addWidget(text('Баға тексерілген күн: '+item.get('checked_at','')+' · Нақты өлшем мен баға дүкенде нақтыланады.','muted'))
        box.addWidget(button('Дүкенде сатып алу',lambda:self.shop_dialog(item),True))
        def own():
            def action():self.store.copy_to_wardrobe(item['id']); dialog.accept(); self.tell('Киім жеке гардеробыңызға қосылды.')
            self.guarded(action)
        box.addWidget(button('Менде бар — гардеробқа қосу',own,True)); box.addWidget(button('Жабу',dialog.accept)); dialog.exec()

    def shop_dialog(self,item):
        url=item.get('product_url','')
        if not url:
            self.tell('Бұл жеке киімге дүкен сілтемесі тіркелмеген.'); return
        dialog=QDialog(self); dialog.setWindowTitle('Қайдан сатып алуға болады?'); dialog.setMinimumWidth(470); box=QVBoxLayout(dialog)
        box.addWidget(text(item['name'],'subtitle')); box.addWidget(text(item['shop'],'title'))
        box.addWidget(text(f"{item['price']:,} ₸ · {item.get('checked_at','')}"))
        box.addWidget(text('Соңғы тексерілген баға. Қазіргі баға, өлшем және қолжетімділік дүкеннің өзінде көрсетіледі.','muted'))
        def open_product():
            from urllib.parse import urlparse
            parsed=urlparse(url)
            if not valid_product_url(url):
                QMessageBox.warning(dialog,'Сілтеме','Тауар сілтемесі дұрыс емес.'); return
            if not QDesktopServices.openUrl(QUrl(url)):QMessageBox.warning(dialog,'Браузер','Браузерді ашу мүмкін болмады.')
        box.addWidget(button(item['shop']+' — тауарды ашу',open_product,True)); box.addWidget(button('Жабу',dialog.accept)); dialog.exec()

    def build_catalog(self,layout):
        layout.addWidget(text('30 киім · 3 дүкен · Сурет пен баға — дүкен дерегі. Қазіргі баға мен өлшемді дүкеннен тексеріңіз.','muted'))
        actions=QHBoxLayout(); actions.addWidget(button('Дүкен киімдерінен образ құрастыру',self.catalog_outfits,True)); actions.addWidget(button('Маған образ таңда',self.surprise_outfit)); layout.addLayout(actions)
        self.build_collection(layout,False)

    def catalog_outfits(self):
        self.show_page('stylist'); self.source.setCurrentIndex(self.source.findData('catalog')); self.generate()

    def surprise_outfit(self):
        import random
        self.show_page('stylist')
        self.occasion.setCurrentText(random.choice(['Оқу','Серуен','Мереке']))
        self.style.setCurrentText(random.choice(STYLES)); self.season.setCurrentText('Көктем')
        self.generate(); self.tell('Жаңа идея дайын! Түс пен бюджетті өз қалауыңызға өзгертіңіз.')
    def build_wardrobe(self,layout): self.build_collection(layout,True)

    def build_collection(self,layout,owned):
        row=QHBoxLayout(); search=QLineEdit(); search.setPlaceholderText('Киім атауын іздеу...'); kind=QComboBox(); kind.addItem('Барлық киім','')
        for k,v in KINDS.items():kind.addItem(v,k)
        style=combo(['Барлық стиль']+STYLES); season=combo(SEASONS)
        row.addWidget(search,2); row.addWidget(kind,1); row.addWidget(style,1); row.addWidget(season,1); layout.addLayout(row)
        controls=QHBoxLayout(); count=text('','muted'); controls.addWidget(count,1)
        if owned:controls.addWidget(button('+ Киім қосу',self.edit_item,True))
        else:
            shop=QComboBox(); shop.setObjectName('shop-filter'); shop.addItem('Барлық дүкен','')
            for name in sorted({r['shop'] for r in self.store.items(owned=0)}):shop.addItem(name,name)
            order=QComboBox(); order.setObjectName('catalog-sort')
            for title,value in [('Бастапқы рет','default'),('Арзаннан қымбатқа','price_asc'),('Қымбаттан арзанға','price_desc'),('Атауы бойынша','name')]:order.addItem(title,value)
            controls.addWidget(shop); controls.addWidget(order)
            price=QSpinBox(); price.setRange(0,1000000); price.setValue(100000); price.setSuffix(' ₸'); controls.addWidget(text('Баға шегі')); controls.addWidget(price)
            self.compare_button=button(f'Салыстыру ({len(self.selected)})',self.compare); controls.addWidget(self.compare_button)
        layout.addLayout(controls); host=QWidget(); grid=QGridLayout(host); grid.setContentsMargins(0,0,0,0); grid.setSpacing(16); layout.addWidget(host)
        def refresh():
            clear(grid); rows=self.store.items(owned=int(owned),query=search.text(),kind=kind.currentData(),style='' if style.currentIndex()==0 else style.currentText(),season=season.currentText(),max_price=None if owned else price.value(),shop='' if owned else shop.currentData(),sort='default' if owned else order.currentData())
            count.setText(f'{len(rows)} киім')
            for i,item in enumerate(rows): grid.addWidget(self.item_card(item),i//3,i%3)
            if not rows:
                frame,body=card(); body.addWidget(text('Әзірге киім жоқ' if owned else 'Киім табылмады','subtitle'))
                body.addWidget(text('Өз киіміңіздің суретін қосыңыз немесе каталогтағы «Менде бар» батырмасын пайдаланыңыз.' if owned else 'Іздеу шарттарын немесе баға шегін өзгертіңіз.','muted')); grid.addWidget(frame,0,0,1,3)
        search.textChanged.connect(refresh); kind.currentIndexChanged.connect(refresh); style.currentIndexChanged.connect(refresh); season.currentIndexChanged.connect(refresh)
        if not owned:
            price.valueChanged.connect(refresh); shop.currentIndexChanged.connect(refresh); order.currentIndexChanged.connect(refresh)
        refresh()

    def edit_item(self,item=None):
        dialog=ItemDialog(self,item)
        if dialog.exec(): self.show_page('wardrobe'); self.tell('Киім сақталды.')

    def delete_item(self,item):
        if QMessageBox.question(self,'Киімді өшіру',f"«{item['name']}» гардеробтан өшірілсін бе?")==QMessageBox.StandardButton.Yes:
            self.store.remove_item(item['id']); self.show_page('wardrobe')

    def compare(self):
        rows=[r for r in self.store.items(owned=0) if r['id'] in self.selected]
        if len(rows)<2:self.tell('Салыстыру үшін 2 немесе 3 киім таңдаңыз.'); return
        dialog=QDialog(self); dialog.setWindowTitle('Киімдерді салыстыру'); dialog.resize(850,540); box=QVBoxLayout(dialog); visuals=QHBoxLayout()
        for r in rows:visuals.addWidget(Garment(r,180))
        box.addLayout(visuals); table=QTableWidget(5,len(rows)); table.setHorizontalHeaderLabels([r['name'] for r in rows]); table.setVerticalHeaderLabels(['Баға','Түс','Стиль','Маусым','Өлшем'])
        from PySide6.QtWidgets import QAbstractItemView
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for c,r in enumerate(rows):
            for j,value in enumerate([f"{r['price']:,} ₸",r['color'],r['style'],r['season'],r['size']]):table.setItem(j,c,QTableWidgetItem(value))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); box.addWidget(table); box.addWidget(button('Жабу',dialog.accept)); dialog.exec()

    def build_stylist(self,layout):
        from chat_ui import build_chat
        build_chat(self,layout)
        frame,body=card(); body.addWidget(text('Сізге арналған үйлесім','subtitle'))
        grid=QGridLayout(); self.occasion=combo(OCCASIONS); self.style=combo(STYLES); self.style.setCurrentText(self.store.profile()['style']); self.season=combo(SEASONS)
        self.budget=QSpinBox(); self.budget.setRange(0,1000000); self.budget.setSingleStep(5000); self.budget.setValue(100000); self.budget.setSuffix(' ₸')
        self.accent=QComboBox(); self.accent.addItem('Кез келген түс','')
        for color in COLORS:self.accent.addItem(color,color)
        self.source=QComboBox()
        for title,value in [('Каталогтан','catalog'),('Өз гардеробымнан','wardrobe'),('Гардероб + каталог','mixed')]:self.source.addItem(title,value)
        for i,(title,field) in enumerate([('Қайда барасыз?',self.occasion),('Стиль',self.style),('Маусым',self.season),('Сатып алу бюджеті',self.budget),('Киімдерді қайдан аламыз?',self.source),('Түс акценті',self.accent)]):
            grid.addWidget(text(title,'muted'),(i//3)*2,i%3); grid.addWidget(field,(i//3)*2+1,i%3)
        body.addLayout(grid); options=QHBoxLayout(); self.outer=QCheckBox('Сырт киім қосу'); self.accessory=QCheckBox('Аксессуар қосу'); options.addWidget(self.outer); options.addWidget(self.accessory); options.addStretch(); body.addLayout(options)
        body.addWidget(text('Таңдалған түс кемінде бір киімде болады. Өз киіміңіз — 0 ₸. Қыста сырт киім автоматты қосылады.','muted'))
        self.generate_button=button('Образдарды ұсыну',self.generate,True); body.addWidget(self.generate_button); layout.addWidget(frame)
        host=QWidget(); self.results=QVBoxLayout(host); self.results.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize); self.results.setContentsMargins(0,0,0,0); self.results.setSpacing(18); layout.addWidget(host)
        self.results.addWidget(text('Қалауыңызды таңдаңыз — үйлесімдерді бірге табайық.','muted'))
        from chat_ui import apply_state
        apply_state(self,self.chat_state)

    def generate(self):
        def action():
            rows=self.store.recommend(self.occasion.currentText(),self.style.currentText(),self.season.currentText(),self.budget.value(),self.source.currentData(),self.outer.isChecked(),self.accessory.isChecked(),self.accent.currentData())
            clear(self.results)
            if not rows:
                frame,body=card(); body.addWidget(text('Осы шарттарға сай толық образ табылмады.','subtitle'))
                body.addWidget(text('Бюджетті арттырыңыз, басқа маусымды таңдаңыз немесе гардеробқа аяқкиім мен негізгі киімдерді қосыңыз. Профильдегі өлшем де ескеріледі.','muted')); self.results.addWidget(frame)
            for i,outfit in enumerate(rows):self.results.addWidget(self.outfit_card(outfit,i+1))
        self.guarded(action)

    def outfit_card(self,outfit,index=1,saved_id=None):
        frame,body=card(); top=QHBoxLayout(); top.addWidget(text(outfit['title'],'subtitle'),1); top.addWidget(text(f"{outfit['total']:,} ₸",'subtitle')); body.addLayout(top)
        frame.setMinimumHeight(420 if len(outfit['items'])<=4 else 700)
        grid=QGridLayout()
        for i,item in enumerate(outfit['items']):
            host=QWidget(); col=QVBoxLayout(host); col.setContentsMargins(0,0,0,0); col.addWidget(Garment(item,145)); col.addWidget(text(item['name'])); col.addWidget(text('Гардеробымнан · 0 ₸' if item['owned'] else f"{item['price']:,} ₸",'muted')); grid.addWidget(host,i//4,i%4)
            if not item['owned'] and item.get('product_url'):
                col.addWidget(text(item.get('shop',''),'muted')); col.addWidget(button('Сатып алу',lambda item=item:self.shop_dialog(item)))
        body.addLayout(grid); body.addWidget(text(outfit['reason'],'muted'))
        if saved_id is None:
            save=button('Образды ұнағандарға сақтау',lambda:None,True)
            save.setObjectName('save-outfit')
            def store():
                added=self.store.save_outfit(outfit); save.setText('✓ Сақталды' if added else '✓ Бұрын сақталған'); save.setEnabled(False)
                self.tell('Образ «Ұнағандар → Образдар» бөлімінде сақталды.')
            save.clicked.connect(lambda:self.guarded(store)); body.addWidget(save)
        else:
            def remove():
                if QMessageBox.question(self,'Образды өшіру','Образ сақталғандардан өшірілсін бе?')==QMessageBox.StandardButton.Yes:
                    self.store.remove_outfit(saved_id); self.show_page('saved')
            body.addWidget(button('Сақталғандардан өшіру',remove))
        return frame

    def build_saved(self,layout):
        navigation=QHBoxLayout(); navigation.addWidget(button('Образдар',lambda:self.saved_section('outfits'))); navigation.addWidget(button('Киімдер',lambda:self.saved_section('clothes'))); layout.addLayout(navigation)
        if getattr(self,'favorites_section','outfits')=='clothes':
            ids=self.store.favorite_ids(); rows=[r for r in self.store.items(owned=0) if r['id'] in ids]
            if not rows:layout.addWidget(text('Каталогтағы ♡ жүрек белгісін басыңыз.','muted'))
            grid=QGridLayout()
            for i,item in enumerate(rows):grid.addWidget(self.item_card(item,compact=True),i//3,i%3)
            layout.addLayout(grid); return
        rows=self.store.outfits()
        if not rows:
            frame,body=card(); body.addWidget(text('Ұнаған образдарыңыз осында сақталады.','subtitle')); body.addWidget(button('Алғашқы образды құрастыру',lambda:self.show_page('stylist'),True)); layout.addWidget(frame)
        for row in rows: layout.addWidget(self.outfit_card(row['outfit'],saved_id=row['id']))

    def saved_section(self,section):
        self.favorites_section=section; self.show_page('saved')

    def build_reports(self,layout):
        summary=self.store.wardrobe_summary()
        frame,body=card(); body.addWidget(text('Жеке гардероб статистикасы','subtitle'))
        body.addWidget(text(f"Киім саны: {summary['total']}    Сақталған образ: {summary['saved_outfits']}    Ұнаған тауар: {summary['favorites']}"))
        table=QTableWidget(len(KINDS),2); table.setHorizontalHeaderLabels(['Киім түрі','Саны'])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide(); table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row,(kind,title) in enumerate(KINDS.items()):
            table.setItem(row,0,QTableWidgetItem(title)); table.setItem(row,1,QTableWidgetItem(str(summary['by_kind'][kind])))
        table.setMinimumHeight(260); body.addWidget(table); layout.addWidget(frame)
        frame,body=card(); body.addWidget(text('Есепті файлға сақтау','subtitle'))
        body.addWidget(text('CSV есебінде жеке гардеробыңыздың атауы, түрі, түсі, стилі, маусымы және өлшемі болады. Файлды Excel-де ашуға болады.','muted'))
        if not summary['total']:body.addWidget(text('Гардеробыңыз бос. CSV файлында тек баған атаулары сақталады.','notice'))
        export=button('CSV есебін жүктеу',lambda:self.guarded(self.export_report),True)
        export.setObjectName('export-wardrobe'); body.addWidget(export); layout.addWidget(frame)

    def export_report(self):
        path,_=QFileDialog.getSaveFileName(self,'Гардероб есебін сақтау','StyleMatch_garderob.csv','CSV файлдары (*.csv)')
        if not path:return
        if not Path(path).suffix:path+='.csv'
        count=self.store.export_wardrobe_csv(path)
        self.tell(f'Есеп сақталды: {count} киім. Файл: {Path(path).name}')

    def build_profile(self,layout):
        profile=self.store.profile(); frame,body=card(); body.addWidget(text('Жеке мәліметтер','subtitle')); form=QFormLayout()
        name=QLineEdit(profile['name']); email=QLineEdit(profile['email']); size=combo(SIZES); size.setCurrentText(profile['size']); style=combo(STYLES); style.setCurrentText(profile['style'])
        for title,field in [('Аты-жөні',name),('Пошта',email),('Киім өлшемі',size),('Ұнататын стиль',style)]:form.addRow(title,field)
        body.addLayout(form)
        def save():
            user=self.accounts.update(self.user['id'],name.text(),email.text())
            self.store.save_profile(user['name'],user['email'],size.currentText(),style.currentText()); self.user=user; self.user_label.setText(user['name']); self.tell('Профиль сақталды.')
        body.addWidget(button('Өзгерістерді сақтау',lambda:self.guarded(save),True)); layout.addWidget(frame)
        frame,body=card(); body.addWidget(text('Құпиясөзді өзгерту','subtitle')); form=QFormLayout(); fields=[]
        for title in ['Қазіргі құпиясөз','Жаңа құпиясөз','Жаңа құпиясөзді қайталау']:
            field=QLineEdit(); field.setEchoMode(QLineEdit.EchoMode.Password); field.setMaxLength(128); fields.append(field); form.addRow(title,field)
        body.addLayout(form)
        def password():
            self.accounts.change_password(self.user['id'],*(f.text() for f in fields))
            for field in fields:field.clear()
            self.tell('Құпиясөз жаңартылды.')
        body.addWidget(button('Құпиясөзді жаңарту',lambda:self.guarded(password))); layout.addWidget(frame)


def main():
    app=QApplication(sys.argv); app.setApplicationName('StyleMatch AI'); app.setFont(QFont('Segoe UI',10))
    try: window=Window()
    except (OSError,sqlite3.Error) as error:
        QMessageBox.critical(None,'StyleMatch AI','Деректерді ашу мүмкін болмады. Архивті жазуға болатын бумаға шығарыңыз.\n'+str(error)); return 1
    window.show(); return app.exec()


if __name__=='__main__':sys.exit(main())
