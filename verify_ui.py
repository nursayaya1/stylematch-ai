import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
from pathlib import Path
from PySide6.QtGui import QFontDatabase,QImage,QColor
from PySide6.QtWidgets import QApplication
from main import Window,ItemDialog

app=QApplication([])
for filename in ('segoeui.ttf','segoeuib.ttf'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+filename)
shots=Path(__file__).parent/'screenshots'; shots.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as directory:
    w=Window(Path(directory)/'data'); w.show(); app.processEvents(); w.grab().save(str(shots/'01-login.png'))
    w.show_auth(True); app.processEvents(); w.grab().save(str(shots/'02-register.png'))
    data=dict(name='Аружан',email='aru@example.com',password='Password123!',confirm='Password123!')
    for key,value in data.items():w.auth_fields[key].setText(value)
    w.auth_submit.click(); app.processEvents(); assert w.user is not None
    assert len(w.store.items(owned=1))==5
    from PySide6.QtWidgets import QPushButton
    w.show_page('catalog'); app.processEvents()
    w.findChild(QPushButton,'favorite-1002').click()
    assert w.findChild(QPushButton,'favorite-1002').text()=='♥'
    assert 1002 in w.store.favorite_ids()
    w.findChild(QPushButton,'wardrobe-1002').click()
    assert len(w.store.items(owned=1))==6
    from art import Garment
    photo=Path(directory)/'upload.png'; illustration=Garment(dict(kind='top',color='Беж'),180); illustration.resize(180,180); illustration.show(); app.processEvents(); illustration.grab().save(str(photo)); illustration.close()
    add=ItemDialog(w); add.name.setText('Менің жемпірім'); add.image=str(photo); add.save(); assert add.result()==1
    uploaded=w.store.items(owned=1)[-1]; assert Path(uploaded['image']).exists(); assert str(w.user_dir) in uploaded['image']
    edit=ItemDialog(w,uploaded); edit.name.setText('Жылы жемпір'); edit.save(); assert edit.result()==1
    w.show_page('stylist'); w.season.setCurrentText('Көктем'); w.generate(); app.processEvents(); assert w.results.count()>0
    save=w.findChild(QPushButton,'save-outfit'); assert save is not None; save.click()
    assert len(w.store.outfits())==1
    from chat_ui import submit
    submit(w,'Оқуға қызғылт образ, 30 мың теңгеге');app.processEvents()
    assert w.chat_state['color']=='Қызғылт' and w.chat_state['budget']==30000
    assert 'образ табылды' in w.chat_history[-1]['content']
    w.grab().save(str(shots/'chat.png'))
    for key,title in w.PAGES+[('profile','Жеке профиль')]:
        w.show_page(key)
        if key=='stylist':w.season.setCurrentText('Көктем'); w.generate()
        app.processEvents(); w.grab().save(str(shots/(key+'.png')))
    from unittest.mock import patch
    w.show_page('reports'); app.processEvents()
    exported=Path(directory)/'wardrobe.csv'
    with patch('main.QFileDialog.getSaveFileName',return_value=(str(exported),'CSV')):
        w.findChild(QPushButton,'export-wardrobe').click()
    assert exported.exists() and '7' in w.notice.text()
    original=exported.read_bytes()
    with patch('main.QFileDialog.getSaveFileName',return_value=('','')):
        w.findChild(QPushButton,'export-wardrobe').click()
    assert exported.read_bytes()==original
    first_id=w.user['id']; w.logout(); assert w.user is None
    assert w.chat_history==[] and w.api_key==''
    w.show_auth(True)
    for key,value in {**data,'name':'Әлия','email':'aliya@example.com'}.items():w.auth_fields[key].setText(value)
    w.auth_submit.click(); assert w.user['id']!=first_id; assert len(w.store.items(owned=1))==5; assert w.store.outfits()==[]
    w.logout(); w.auth_fields['email'].setText(data['email']); w.auth_fields['password'].setText(data['password']); w.auth_submit.click()
    assert len(w.store.items(owned=1))==7; assert len(w.store.outfits())==1
    assert 1002 in w.store.favorite_ids()
    w.saved_section('clothes'); app.processEvents(); w.grab().save(str(shots/'favorites-clothes.png'))
    from unittest.mock import patch
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPushButton
    product=w.store.items(owned=0)[0]
    def buy():
        dialog=app.activeModalWidget()
        buttons=dialog.findChildren(QPushButton)
        next(b for b in buttons if b.text().startswith('Lamoda.kz')).click()
        dialog.accept()
    with patch('main.QDesktopServices.openUrl',return_value=True) as opened:
        QTimer.singleShot(50,buy); w.shop_dialog(product)
        assert opened.call_count==1
        assert opened.call_args.args[0].toString()==product['product_url']
    w.close()
print('UI passed: registration, login/logout, photo import, edit, all pages, recommendations, per-user isolation and persistence.')
