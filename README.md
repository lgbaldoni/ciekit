# CIEKit

![License: GPL v3](https://img.shields.io/badge/license-GPLv3-blue.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![UI: PySide6](https://img.shields.io/badge/UI-PySide6-41cd52.svg)
![Platform: Linux](https://img.shields.io/badge/platform-Linux-lightgrey.svg)

Applicazione desktop nativa per Linux dedicata alla gestione della **Carta
d'Identità Elettronica italiana (CIE 3.0)**, alla **firma digitale** conforme
eIDAS e alla **verifica dei documenti firmati**, basata su **PySide6 (Qt6)** e
sulla libreria nativa [libopencie-pkcs11](https://github.com/M0Rf30/opencie-pkcs11).

---

## Funzionalità principali

### 1. Gestione CIE 3.0
* **Rilevamento automatico PC/SC**: monitoraggio in tempo reale dei lettori
  smartcard e dell'appoggio della carta contactless.
* **Facsimile visivo della tessera**: rendering vettoriale della CIE 3.0
  popolato automaticamente dai campi X.509 (Cognome, Nome, Codice Fiscale,
  Numero Carta, Validità del certificato).
* **Lettura dati dal chip su richiesta**: estrazione dei Data Group **DG1**
  (MRZ) e **DG2** (foto tessera) tramite **CAN** (6 cifre, non consuma
  tentativi PIN) oppure PIN per i lettori senza supporto PACE, con
  visualizzazione della foto **esclusivamente in memoria RAM** (nessun
  salvataggio su disco).
* **Manutenzione carta e certificati**: abbinamento, rimozione, esportazione
  del certificato pubblico (`.cer` / `.pem`), cambio PIN e sblocco PIN tramite
  codice PUK.

### 2. Firma Digitale & Marca Temporale
* **Formati supportati**: **CAdES** (`.p7m`), **PAdES** (`.pdf`) e **XAdES**
  (`.xml`).
* **Modalità Batch**: selezione multipla o Drag & Drop di più documenti con
  salvataggio in una cartella di destinazione. I nomi duplicati vengono
  numerati, i file esistenti si sovrascrivono solo dopo conferma, un PIN
  errato interrompe il lotto e al termine viene mostrato l'esito per file.
* **Firma grafica PAdES**: anteprima interattiva del PDF (`QtPdf`) per
  selezionare pagina e posizione del riquadro con il mouse, con timbro grafico
  generato automaticamente o personalizzabile (`.png` / `.jpg`).
* **Marca temporale RFC 3161**: richiesta opzionale al server TSA configurato
  (anche con autenticazione). Il token viene salvato accanto al file firmato
  come file separato `.tsr`; non viene incorporato nella firma.

### 3. Verifica ed Estrazione
* **Controllo validità e revoca**: verifica crittografica delle firme e
  controllo online dello stato dei certificati (**OCSP / CRL**), con supporto
  a proxy HTTP.
* **Estrazione `.p7m`**: recupero del documento originale dalle buste firmate
  CAdES.

Le password del server TSA e del proxy sono salvate nel portachiavi di sistema
(Secret Service) tramite `keyring`, non nel file di configurazione.

---

## Requisiti di sistema

Per l'esecuzione e la pacchettizzazione su distribuzioni Linux (Fedora,
openSUSE, RHEL/Alma/Rocky):

* `python3 >= 3.11`
* `python3-pyside6` (inclusi il modulo `QtPdf` e il plugin immagini SVG)
* `python3-cryptography`
* `python3-pyscard`
* `python3-keyring`
* `opencie-pkcs11` e `python3-opencie-pkcs11` >= 0.4.0 (`libopencie-pkcs11.so.1`)
* `pcsc-lite` e `pcsc-lite-ccid` (con demone/socket `pcscd` attivo)

---

## Installazione

### Installazione standard (via `pip` / wheel PEP 517)
```bash
pip install --no-build-isolation --no-deps .
```

`--no-deps` usa le dipendenze installate dal sistema: il binding
`opencie-pkcs11` non è pubblicato su PyPI.

### Pacchettizzazione
Il wheel non installa file desktop né icone. Nel pacchetto di distribuzione:

```bash
install -Dm644 data/io.github.lgbaldoni.ciekit.desktop \
    %{buildroot}%{_datadir}/applications/io.github.lgbaldoni.ciekit.desktop
install -Dm644 ciekit/resources/io.github.lgbaldoni.ciekit.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/io.github.lgbaldoni.ciekit.svg
```

### Avvio da sorgenti (sviluppo)
```bash
python3 -m ciekit.main
```

### Test
```bash
pip install pytest ruff
ruff check .
pytest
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

# Firma un file .p7m invece di verificarlo
ciekit --sign /percorso/documento.p7m

# Forza la modalità verifica su un file (es. PDF o XML firmato)
ciekit --verify /percorso/documento_signed.pdf
```

---

## Struttura del progetto

```text
ciekit/
├── ciekit/
│   ├── core/
│   │   ├── card_thread.py        # Thread unico per tutte le chiamate a libopencie-pkcs11
│   │   ├── cie_service.py        # Abbinamento CIE, lettura X.509, DG1/DG2, PIN/PUK
│   │   ├── errors.py             # Traduzione errori PKCS#11 (PIN errato/bloccato)
│   │   ├── formats.py            # Formati di firma e nomi dei file firmati
│   │   ├── mrz.py                # Parsing MRZ TD1 dal DG1
│   │   ├── settings.py           # Preferenze (QSettings) e password (keyring)
│   │   ├── sign_service.py       # Firma CAdES/PAdES/XAdES, TSA, Verifica, Estrazione
│   │   └── stamp_generator.py    # Generazione timbro grafico PNG per firma PAdES
│   ├── resources/
│   │   └── io.github.lgbaldoni.ciekit.svg
│   ├── ui/
│   │   ├── cie_facsimile.py      # Widget facsimile vettoriale della CIE 3.0
│   │   ├── cie_management_tab.py # Interfaccia gestione CIE e lettori
│   │   ├── drop_zone.py          # Area Drag & Drop singola e multipla
│   │   ├── home_tab.py           # Schermata introduttiva
│   │   ├── pdf_picker.py         # Selettore visivo posizione firma PAdES (QtPdf)
│   │   ├── settings_tab.py       # Interfaccia configurazione TSA e Proxy HTTP
│   │   ├── sign_tab.py           # Interfaccia firma singola e batch
│   │   ├── verify_tab.py         # Interfaccia verifica ed estrazione .p7m
│   │   └── theme.py              # Foglio di stile QSS e banner di stato
│   ├── app_info.py               # ID applicazione e icona
│   ├── cli.py                    # Parser argomenti CLI
│   └── main.py                   # Entry point
├── data/
│   └── io.github.lgbaldoni.ciekit.desktop
├── tests/
├── pyproject.toml
├── README.md
└── LICENSE
```

---

## Licenza

Distribuito sotto licenza **GNU General Public License v3.0 o successiva
(`GPL-3.0-or-later`)**. Consulta il file [`LICENSE`](LICENSE) per il testo
completo.
