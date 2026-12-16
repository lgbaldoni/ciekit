# CIEKit

![License: GPL v3](https://shields.io)
![Python](https://shields.io)
![UI: PySide6](https://shields.io)
![Platform: Linux](https://shields.io)

Applicazione desktop nativa per Linux dedicata alla gestione della **Carta
d'Identità Elettronica italiana (CIE 3.0)**, alla **firma digitale** conforme
eIDAS e alla **verifica dei documenti firmati**, basata su **PySide6 (Qt6)** e
sulla libreria nativa ![libopencie-pkcs11](https://github.com/M0Rf30/opencie-pkcs11).

---

## Funzionalità principali

### 1. Gestione CIE 3.0
* **Rilevamento automatico PC/SC**: monitoraggio in tempo reale dei lettori
  smartcard e dell'appoggio della carta contactless.
* **Facsimile visivo della tessera**: rendering vettoriale della CIE 3.0
  popolato automaticamente dai campi X.509 (Cognome, Nome, Codice Fiscale,
  Numero Carta, Validità del certificato).
* **Lettura dati dal chip su richiesta**: estrazione dei Data Group **DG1**
  (dati anagrafici MRZ) e **DG2** (foto tessera) tramite PIN, con
  visualizzazione della foto **esclusivamente in memoria RAM** (nessun
  salvataggio su disco).
* **Manutenzione carta e certificati**: abbinamento, rimozione, esportazione
  del certificato pubblico (`.cer` / `.pem`), contatore firme, cambio PIN e
  sblocco PIN tramite codice PUK.

### 2. Firma Digitale & Marca Temporale
* **Formati supportati**: **CAdES** (`.p7m`), **PAdES** (`.pdf`) e **XAdES**
  (`.xml`).
* **Modalità Batch**: selezione multipla o Drag & Drop di più documenti
  contemporaneamente con salvataggio in blocco in una cartella di
  destinazione.
* **Firma grafica PAdES**: anteprima interattiva del PDF (`QtPdf`) per
  selezionare pagina e posizione del riquadro con il mouse, con timbro grafico
  generato automaticamente o personalizzabile (`.png` / `.jpg`).
* **Marcatura Temporale RFC 3161**: apposizione opzionale di marca temporale
  tramite server TSA configurabile (anche con autenticazione).

### 3. Verifica ed Estrazione
* **Controllo validità e revoca**: verifica crittografica delle firme e
  controllo online dello stato dei certificati (**OCSP / CRL**), con supporto
  a proxy HTTP.
* **Estrazione `.p7m`**: recupero del documento originale dalle buste firmate
  CAdES.

---

## Requisiti di sistema

Per l'esecuzione e la pacchettizzazione su distribuzioni Linux (Fedora,
openSUSE, RHEL/Alma/Rocky):

* `python3 >= 3.11`
* `python3-pyside6` (inclusi i moduli `QtPdf` e `QtSvgWidgets`)
* `python3-cryptography`
* `python3-pyscard`
* `opencie-pkcs11` e `python3-opencie-pkcs11` (`libopencie-pkcs11.so.1`)
* `pcsc-lite` e `pcsc-lite-ccid` (con demone/socket `pcscd` attivo)

---

## Installazione

### Installazione standard (via `pip` / wheel PEP 517)
```bash
pip install --no-build-isolation --no-deps .
```

### Avvio da sorgenti (sviluppo)
```bash
python3 -m ciekit.main
```

---

## Utilizzo da riga di comando

```text
usage: ciekit [-h] [--sign | --verify] [files ...]
```

### Esempi pratici
```bash
# Avvio normale dell'interfaccia grafica
ciekit

# Apre la scheda Firma Digitale con un documento precaricato
ciekit /percorso/documento.pdf

# Apre la scheda Firma Digitale in modalità Batch con più documenti
ciekit doc1.pdf doc2.pdf doc3.pdf

# Apre direttamente la scheda Verifica / Estrai per un file .p7m
ciekit /percorso/documento.p7m

# Forza la modalità verifica su qualsiasi file (es. PDF o XML firmato)
ciekit --verify /percorso/documento_signed.pdf
```

---

## Struttura del progetto

```text
ciekit/
├── ciekit/
│   ├── core/
│   │   ├── card_thread.py        # Thread dedicato PC/SC per sicurezza thread-safety
│   │   ├── cie_service.py        # Abbinamento CIE, lettura X.509, DG1/DG2, PIN/PUK
│   │   ├── settings.py           # Gestione preferenze persistenti (QSettings)
│   │   ├── sign_service.py       # Firma CAdES/PAdES/XAdES, TSA, Verifica, Estrazione
│   │   └── stamp_generator.py    # Generazione timbro grafico PNG per firma PAdES
│   ├── ui/
│   │   ├── cie_facsimile.py      # Widget facsimile vettoriale della CIE 3.0
│   │   ├── cie_management_tab.py # Interfaccia gestione CIE e lettori
│   │   ├── drop_zone.py          # Area Drag & Drop singola e multipla
│   │   ├── home_tab.py           # Schermata introduttiva
│   │   ├── pdf_picker.py         # Selettore visivo posizione firma PAdES (QtPdf)
│   │   ├── settings_tab.py       # Interfaccia configurazione TSA e Proxy HTTP
│   │   ├── sign_tab.py           # Interfaccia firma singola e batch
│   │   ├── verify_tab.py         # Interfaccia verifica ed estrazione .p7m
│   │   └── theme.py              # Foglio di stile QSS adattivo KDE Breeze
│   └── main.py                   # Entry point e parser argomenti CLI
├── data/
│   ├── org.ciekit.desktop.desktop
│   └── org.ciekit.desktop.svg
├── pyproject.toml
├── README.md
└── LICENSE
```

---

## Licenza

Distribuito sotto licenza **GNU General Public License v3.0 o successiva
(`GPL-3.0-or-later`)**. Consulta il file [`LICENSE`](LICENSE) per il testo
completo.
