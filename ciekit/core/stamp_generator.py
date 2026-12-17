from datetime import datetime
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

def generate_default_stamp_png(holder_name: str, fiscal_code: str, include_date: bool = True) -> bytes:
    """Genera un timbro grafico PNG standard per firma PAdES."""
    width, height = 460, 140
    img = QImage(width, height, QImage.Format_ARGB32)
    img.fill(QColor(255, 255, 255, 235))

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)

    # Bordo istituzionale azzurro CIE
    painter.setPen(QPen(QColor("#2471a3"), 3.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(2, 2, width - 4, height - 4), 10.0, 10.0)

    # Fascia laterale verde-bianco-rosso
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#009246"))
    painter.drawRect(QRectF(12, 16, 6, height - 32))
    painter.setBrush(QColor("#dddddd"))
    painter.drawRect(QRectF(18, 16, 6, height - 32))
    painter.setBrush(QColor("#ce2b37"))
    painter.drawRect(QRectF(24, 16, 6, height - 32))

    # Testo timbro
    painter.setPen(QColor("#154360"))
    painter.setFont(QFont("Sans Serif", 10, QFont.Bold))
    painter.drawText(QRectF(42, 16, width - 54, 24), Qt.AlignLeft | Qt.AlignVCenter, "FIRMATO DIGITALMENTE DA:")

    painter.setPen(QColor("#0e2f44"))
    painter.setFont(QFont("Sans Serif", 13, QFont.Bold))
    name = painter.fontMetrics().elidedText(holder_name.upper(), Qt.ElideRight, width - 54)
    painter.drawText(QRectF(42, 42, width - 54, 30), Qt.AlignLeft | Qt.AlignVCenter, name)

    painter.setPen(QColor("#2c3e50"))
    painter.setFont(QFont("Monospace", 10))
    painter.drawText(QRectF(42, 74, width - 54, 24), Qt.AlignLeft | Qt.AlignVCenter, f"CF: {fiscal_code.upper()}")

    if include_date:
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        painter.setPen(QColor("#566573"))
        painter.setFont(QFont("Sans Serif", 9))
        painter.drawText(QRectF(42, 100, width - 54, 22), Qt.AlignLeft | Qt.AlignVCenter, f"Data: {now_str}")

    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())
