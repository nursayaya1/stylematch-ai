"""Code-native garment illustrations; user photos are displayed when supplied."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen,QPixmap
from PySide6.QtWidgets import QWidget
from store import COLORS
from pathlib import Path


class FashionHero(QWidget):
    def __init__(self):
        super().__init__(); self.setMinimumSize(320,380)
        self.photo=QPixmap(str(Path(__file__).parent/'assets/products/mp002xw1e2mn.jpg'))

    def paintEvent(self,event):
        from PySide6.QtGui import QLinearGradient,QFont
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip=QPainterPath(); clip.addRoundedRect(QRectF(self.rect()),20,20); p.setClipPath(clip)
        photo=self.photo.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap((self.width()-photo.width())//2,(self.height()-photo.height())//2,photo)
        gradient=QLinearGradient(0,self.height()*.55,0,self.height()); gradient.setColorAt(0,QColor(25,20,16,0)); gradient.setColorAt(1,QColor(25,20,16,200)); p.fillRect(self.rect(),gradient)
        p.setPen(QColor('white')); p.setFont(QFont('Segoe UI',24,QFont.Weight.DemiBold))
        p.drawText(QRectF(26,self.height()-110,self.width()-52,80),Qt.TextFlag.TextWordWrap,'Өзіңе жарасатын стиль.'); p.end()


class Garment(QWidget):
    def __init__(self,item,height=170):
        super().__init__(); self.item=item; self.setMinimumHeight(height)
        self.setMaximumHeight(height); self.setMinimumWidth(110)

    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#fce7ef')); p.drawRoundedRect(self.rect(),14,14)
        if self.item.get('image'):
            path=self.item['image']
            if path.startswith('@assets/'):path=str(Path(__file__).parent/path[1:])
            pix=QPixmap(path)
            if not pix.isNull():
                pix=pix.scaled(self.width()-20,self.height()-14,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap((self.width()-pix.width())//2,(self.height()-pix.height())//2,pix); p.end(); return
        p.translate(self.width()/2,self.height()/2); scale=min(self.width()/190,self.height()/180); p.scale(scale,scale)
        color=QColor(COLORS.get(self.item.get('color'),'#b09aca'))
        p.setBrush(color); p.setPen(QPen(color.darker(120),1.5))
        path=QPainterPath(); kind=self.item.get('kind','top'); name=self.item.get('name','')
        if kind in ('top','outer'):
            points=[(-25,-60),(-56,-44),(-75,-2),(-51,8),(-33,-20),(-34,65),(34,65),(33,-20),(51,8),(75,-2),(56,-44),(25,-60)]
            path.moveTo(*points[0])
            for xy in points[1:]: path.lineTo(*xy)
            path.quadTo(0,-32,-25,-60); p.drawPath(path)
            if kind=='outer' or 'жейде' in name:
                p.drawLine(0,-40,0,64)
                for y in (-10,12,34,55): p.drawEllipse(-2,y,4,4)
            else:
                p.drawArc(QRectF(-24,-70,48,27),180*16,180*16)
                p.drawLine(-31,56,31,56)
        elif kind=='bottom':
            if 'белдемше' in name:
                path.moveTo(-26,-62); path.lineTo(26,-62); path.lineTo(52,58); path.quadTo(0,76,-52,58); path.closeSubpath()
            else:
                path.moveTo(-35,-68); path.lineTo(35,-68); path.lineTo(42,65); path.lineTo(10,65); path.lineTo(0,-9); path.lineTo(-10,65); path.lineTo(-42,65); path.closeSubpath()
            p.drawPath(path); p.drawLine(-32,-55,32,-55)
        elif kind=='dress':
            path.moveTo(-18,-70); path.lineTo(-34,-56); path.lineTo(-24,-5); path.lineTo(-57,67); path.quadTo(0,79,57,67); path.lineTo(24,-5); path.lineTo(34,-56); path.lineTo(18,-70); path.quadTo(0,-44,-18,-70)
            p.drawPath(path); p.drawLine(-24,-5,24,-5)
        elif kind=='shoes':
            for dx,dy in ((-10,-24),(12,23)):
                p.save(); p.translate(dx,dy)
                path=QPainterPath(); path.moveTo(-52,8); path.lineTo(-40,-24); path.lineTo(-8,-13); path.lineTo(12,3); path.quadTo(64,2,64,21); path.lineTo(-53,21); path.closeSubpath(); p.drawPath(path)
                p.setPen(QPen(QColor('#e0d9d1'),4)); p.drawLine(-50,18,60,18)
                p.setPen(QPen(color.darker(130),2))
                for x in (-9,0,9): p.drawLine(x,-6,x+10,0)
                p.restore()
        elif 'шарф' in name:
            p.drawRoundedRect(-32,-65,35,125,6,6); p.drawRoundedRect(0,-55,30,110,6,6)
        else:
            p.drawRoundedRect(-52,-15,104,83,12,12)
            p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(color.darker(130),7)); p.drawArc(QRectF(-28,-57,56,80),0,180*16)
            p.setPen(QPen(color.lighter(130),2)); p.drawLine(-48,6,48,6)
        p.end()
