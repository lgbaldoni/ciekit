# AGENTS.md - Linee guida per lo sviluppo di CIEKit

## Architettura e Vincoli Critici

1. **Thread-safety PC/SC & `libopencie-pkcs11`**:
   - Tutte le chiamate alla libreria nativa (`cie.enable`, `cie.sign`, `cie.verify`, `cie.change_pin`, `cie.unblock_pin`, `cie.read_dgs`) **devono** essere eseguite esclusivamente tramite l'istanza condivisa `CardWorkerThread` (`ciekit/core/card_thread.py`). Non eseguire chiamate bloccanti o concorrenti da altri thread o dal thread UI principale.
   - Evitare connessioni PC/SC esclusive (`SCARD_SHARE_EXCLUSIVE`) durante il monitoraggio lettori (`CardMonitor`).

2. **Gestione Certificati X.509 (`cie.get_certificate`)**:
   - `libopencie-pkcs11` restituisce un buffer fisso da 2048 byte con padding finale. Calcolare sempre la lunghezza ASN.1 reale dai primi 4 byte (`4 + int.from_bytes(cert_der[2:4], "big")`) prima di passare i dati a `cryptography.x509.load_der_x509_certificate`.

3. **Coordinate Firma Grafica PAdES**:
   - I parametri `x, y, w, h` passati a `cie.sign()` sono frazioni normalizzate della pagina (`0.0` – `1.0`) con **origine in basso a sinistra** (asse Y misurato dal bordo inferiore della pagina verso il lato inferiore del riquadro firma).

4. **Privacy Dati Chip (DG1 / DG2)**:
   - La foto tessera estratta tramite `cie.read_dgs(pin)` deve restare **esclusivamente in memoria RAM** (`QImage`) e non deve mai essere salvata su disco né nella cache locale.

5. **Dipendenze**:
   - Mantenere compatibilità con i pacchetti standard Linux/RPM (`python3-pyside6`, `python3-cryptography`, `python3-pyscard`, `opencie-pkcs11`). Non aggiungere dipendenze esterne non pacchettizzate.
