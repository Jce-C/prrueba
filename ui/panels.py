import os
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPainter, QPixmap, QColor, QPainterPath, QPen, QBitmap

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _buscar_imagen():
    for carpeta in ('img', 'assets'):
        ruta = os.path.join(_RAIZ, carpeta, 'uni.jpg')
        if os.path.exists(ruta):
            return ruta
    return ''


RUTA_IMAGEN = _buscar_imagen()


def _hacer_blur(ruta, pasadas=3, divisor=8):
    px = QPixmap(ruta)
    if px.isNull():
        return None
    w, h = px.width(), px.height()
    tmp = px
    for _ in range(pasadas):
        tmp = tmp.scaled(max(1, w // divisor), max(1, h // divisor),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        tmp = tmp.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return tmp


_BLUR_PX = None


def _get_blur():
    global _BLUR_PX
    if _BLUR_PX is None and RUTA_IMAGEN:
        _BLUR_PX = _hacer_blur(RUTA_IMAGEN, pasadas=3, divisor=8)
    return _BLUR_PX


class PanelFondoCompleto(QWidget):
    """Widget raiz: pinta la imagen desenfocada como fondo de toda la ventana."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = _get_blur()

    def paintEvent(self, event):
        p = QPainter(self)
        if self._pixmap:
            scaled = self._pixmap.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (self.width()  - scaled.width())  // 2
            y = (self.height() - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
            p.fillRect(self.rect(), QColor(0, 0, 0, 155))
        else:
            p.fillRect(self.rect(), QColor('#0d0d0d'))
        p.end()


class MacCard(QWidget):
    """Tarjeta flotante estilo macOS con esquinas redondeadas y fondo semitransparente."""

    RADIO = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet('background: transparent;')
        self.setAutoFillBackground(False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.RADIO, self.RADIO)
        p.fillPath(path, QColor(13, 13, 13, 228))
        pen = QPen(QColor(255, 255, 255, 22))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.drawPath(path)
        p.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Usar QBitmap para mask con esquinas redondeadas suaves
        bmp = QBitmap(self.size())
        bmp.fill(Qt.color0)
        p = QPainter(bmp)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.color1)
        p.drawRoundedRect(bmp.rect(), self.RADIO, self.RADIO)
        p.end()
        self.setMask(bmp)

