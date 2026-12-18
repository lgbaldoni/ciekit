# AGENTS.md - Linee guida per lo sviluppo di CIEKit

## Architettura e Vincoli Critici

1. **Thread-safety PC/SC & `libopencie-pkcs11`**:
   - Tutte le chiamate alla libreria nativa (`cie.enable`, `cie.sign`, `cie.verify`, `cie.change_pin`, `cie.unblock_pin`, `cie.read_dgs`, `cie.read_dgs_can`, ...) **devono** passare dall'unico `CardWorkerThread` (`ciekit/core/card_thread.py`), creato dalla finestra principale. Non eseguire chiamate bloccanti o concorrenti da altri thread o dal thread UI.
   - I job avviati dall'utente usano `submit(...)`; i job periodici o di sola lettura rapida usano `submit(..., background=True)`. La finestra non si chiude finché un job non background è in corso.
   - Leggere `AppSettings` (QSettings, keyring) solo dal thread UI, prima di accodare il job.
   - Evitare connessioni PC/SC esclusive (`SCARD_SHARE_EXCLUSIVE`) durante il monitoraggio lettori (`CardMonitor`).

2. **Tipo di firma (`cie.sign`)**:
   - `sig_type` deve essere `"p7m"`, `"pdf"` o `"xml"` (`SignFormat.lib_type` in `ciekit/core/formats.py`). Qualsiasi altro valore produce silenziosamente una busta CAdES.

3. **Coordinate Firma Grafica PAdES**:
   - `page` è 0-based (l'interfaccia mostra le pagine da 1). I parametri `x, y, w, h` passati a `cie.sign()` sono frazioni della pagina (`0.0` – `1.0`) con **origine in basso a sinistra** (`y` misurato dal bordo inferiore della pagina al lato inferiore del riquadro). `w == 0` o `h == 0` = firma invisibile.

4. **Errori PIN**:
   - Usare `ciekit.core.errors.describe()` per tradurre `PKCS11Error`. Un `PinError` interrompe l'operazione (es. lotto di firme): non ripetere mai automaticamente con lo stesso PIN.

5. **Privacy Dati Chip (DG1 / DG2)**:
   - Preferire `cie.read_dgs_can` (CAN) a `cie.read_dgs` (PIN). La foto deve restare **esclusivamente in memoria RAM** (`QImage`) e non deve mai essere salvata su disco né nella cache locale.

6. **Segreti**:
   - Password TSA e credenziali proxy vanno nel portachiavi (`keyring`), mai in QSettings.

7. **Dipendenze**:
   - Mantenere compatibilità con i pacchetti standard Linux/RPM (`python3-pyside6`, `python3-cryptography`, `python3-pyscard`, `python3-keyring`, `opencie-pkcs11`). Non aggiungere dipendenze esterne non pacchettizzate.

8. **Verifica**:
   - `ruff check .` e `pytest` devono passare. La logica pura (formati, MRZ, CLI) sta in moduli senza dipendenze native ed è coperta da test.
