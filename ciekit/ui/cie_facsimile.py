from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QLinearGradient, QPen, QFont, QBrush, QPainterPath, QImage
)
from PySide6.QtWidgets import QWidget

class CIECardFacsimileWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(430, 275)
        self.setMaximumSize(490, 315)
        self._surname = "-"
        self._given_name = "-"
        self._fiscal_code = "-"
        self._doc_number = "-"
        self._pan = "-"
        self._valid_from = "-"
        self._valid_until = "-"
        self._birth_date = ""
        self._sex = ""
        self._card_expiry = ""
        self._mrz_override: tuple[str, str, str] | None = None
        self._photo_image: QImage | None = None
        self._has_data = False

    def set_card_data(self, details) -> None:
        self._given_name = details.given_name.upper()
        self._surname = details.surname.upper()
        self._fiscal_code = details.fiscal_code.upper()
        self._doc_number = details.document_number.upper()
        self._pan = details.pan.upper()
        self._valid_from = details.valid_from
        self._valid_until = details.valid_until
        self._birth_date = ""
        self._sex = ""
        self._card_expiry = ""
        self._mrz_override = None
        self._photo_image = None
        self._has_data = True
        self.update()

    def set_chip_dgs(self, dg_data) -> None:
        self._birth_date = dg_data.birth_date
        self._sex = dg_data.sex
        self._card_expiry = dg_data.expiry_date
        self._mrz_override = dg_data.mrz_lines
        if dg_data.photo_png:
            img = QImage.fromData(dg_data.photo_png)
            self._photo_image = img if not img.isNull() else None
        self.update()

    def clear_data(self) -> None:
        self._surname = "-"
        self._given_name = "-"
        self._fiscal_code = "-"
        self._doc_number = "-"
        self._pan = "-"
        self._valid_from = "-"
        self._valid_until = "-"
        self._birth_date = ""
        self._sex = ""
        self._card_expiry = ""
        self._mrz_override = None
        self._photo_image = None
        self._has_data = False
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        w = float(self.width())
        h = float(self.height())
        margin = 4.0
        card_rect = QRectF(margin, margin, w - 2 * margin, h - 2 * margin)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(card_rect, 14.0, 14.0)
        painter.setClipPath(clip_path)

        # 1. Sfondo gradiente istituzionale CIE
        bg_grad = QLinearGradient(0, 0, w, h)
        bg_grad.setColorAt(0.0, QColor("#eef7fc"))
        bg_grad.setColorAt(0.55, QColor("#cce6f7"))
        bg_grad.setColorAt(1.0, QColor("#a5d1ef"))
        painter.fillRect(card_rect, QBrush(bg_grad))

        painter.setPen(QPen(QColor(52, 152, 219, 45), 1.0))
        painter.setBrush(Qt.NoBrush)
        for radius in (32, 46, 60):
            painter.drawEllipse(QRectF(w - 110 - radius, 65 - radius, radius * 2, radius * 2))

        # 2. Intestazione Repubblica Italiana + Tricolore
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#009246"))
        painter.drawRect(QRectF(18, 16, 8, 18))
        painter.setBrush(QColor("#ffffff"))
        painter.drawRect(QRectF(26, 16, 8, 18))
        painter.setBrush(QColor("#ce2b37"))
        painter.drawRect(QRectF(34, 16, 8, 18))

        painter.setPen(QColor("#154360"))
        painter.setFont(QFont("Sans Serif", 8, QFont.Bold))
        painter.drawText(QRectF(48, 14, 240, 14), Qt.AlignLeft | Qt.AlignVCenter, "REPUBBLICA ITALIANA")

        painter.setPen(QColor("#1f618d"))
        painter.setFont(QFont("Sans Serif", 7, QFont.Bold))
        painter.drawText(QRectF(48, 25, 240, 12), Qt.AlignLeft | Qt.AlignVCenter, "CARTA D'IDENTITÀ ELETTRONICA")

        painter.setPen(QColor("#154360"))
        painter.setFont(QFont("Monospace", 8.5, QFont.Bold))
        doc_label = self._doc_number if self._has_data else "CIE 3.0"
        painter.drawText(QRectF(w - 180, 16, 162, 18), Qt.AlignRight | Qt.AlignVCenter, doc_label)

        # 3. Riquadro foto (foto reale se letta da DG2, altrimenti sagoma)
        photo_rect = QRectF(18, 46, 80, 102)
        painter.setBrush(QColor("#d9ecf8"))
        painter.setPen(QPen(QColor("#5499c7"), 1.2))
        painter.drawRoundedRect(photo_rect, 6.0, 6.0)

        if self._photo_image is not None:
            photo_clip = QPainterPath()
            photo_clip.addRoundedRect(photo_rect.adjusted(1.5, 1.5, -1.5, -1.5), 5.0, 5.0)
            painter.save()
            painter.setClipPath(photo_clip)
            painter.drawImage(photo_rect, self._photo_image)
            painter.restore()
        else:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#7fb3d5"))
            painter.drawEllipse(QRectF(44, 62, 28, 28))
            silhouette = QPainterPath()
            silhouette.moveTo(32, 136)
            silhouette.quadTo(58, 100, 84, 136)
            painter.drawPath(silhouette)

        # 4. Campi Anagrafici (solo contactless)
        def draw_field(x: float, y: float, label: str, value: str, bold: bool = True):
            painter.setPen(QColor("#2471a3"))
            painter.setFont(QFont("Sans Serif", 6, QFont.Bold))
            painter.drawText(QRectF(x, y, 270, 10), Qt.AlignLeft, label)
            painter.setPen(QColor("#0e2f44"))
            painter.setFont(QFont("Sans Serif", 8.5, QFont.Bold if bold else QFont.Normal))
            painter.drawText(QRectF(x, y + 9, 280, 16), Qt.AlignLeft, value)

        draw_field(110, 44, "COGNOME / SURNAME", self._surname)
        draw_field(110, 70, "NOME / GIVEN NAME", self._given_name)

        if self._birth_date:
            draw_field(110, 96, "NASCITA / BIRTH  •  SESSO", f"{self._birth_date}   ({self._sex})", bold=False)
            draw_field(110, 122, "CODICE FISCALE  •  SCADENZA CIE", f"{self._fiscal_code}  •  {self._card_expiry}")
        else:
            draw_field(110, 96, "CODICE FISCALE / FISCAL CODE", self._fiscal_code)
            draw_field(110, 122, "VALIDITÀ CERTIFICATO / VALIDITY", f"{self._valid_from}  →  {self._valid_until}", bold=False)

        # 5. Simbolo Contactless NFC a destra
        painter.setPen(QPen(QColor("#1f618d"), 1.8, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        nfc_x, nfc_y = w - 32, 122
        for r in (6, 11, 16):
            painter.drawArc(QRectF(nfc_x - r, nfc_y - r, r * 2, r * 2), -45 * 16, 90 * 16)

        # 6. Banda MRZ inferiore
        mrz_rect = QRectF(14, h - 54, w - 28, 40)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 200))
        painter.drawRoundedRect(mrz_rect, 5.0, 5.0)

        painter.setPen(QColor("#2c3e50"))
        painter.setFont(QFont("Monospace", 7.2))
        if self._mrz_override:
            mrz_line1, mrz_line2, mrz_line3 = self._mrz_override
        else:
            mrz_line1 = f"C<ITA{self._doc_number:<25}"[:30].replace(" ", "<")
            mrz_line2 = f"PAN<{self._pan:<26}"[:30].replace(" ", "<")
            mrz_line3 = f"{self._surname}<<{self._given_name}".replace(" ", "<")[:30].ljust(30, "<")

        painter.drawText(QRectF(20, h - 51, w - 40, 13), Qt.AlignLeft, mrz_line1)
        painter.drawText(QRectF(20, h - 39, w - 40, 13), Qt.AlignLeft, mrz_line2)
        painter.drawText(QRectF(20, h - 27, w - 40, 13), Qt.AlignLeft, mrz_line3)

        # Bordo esterno tessera
        painter.setClipping(False)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#2471a3"), 2.0))
        painter.drawRoundedRect(card_rect, 14.0, 14.0)
