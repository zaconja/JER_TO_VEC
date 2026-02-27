# Pink Pig monitor slobodnih stolova

Mali Python alat koji periodički provjerava status rezervacije na stranici i šalje obavijest čim detektira slobodan stol.

## Napomena o korištenju

- Alat koristi **umjerene intervale** provjere (nasumično između minimalne i maksimalne vrijednosti) kako ne bi stvarao agresivan promet.
- Ne uključuje zaobilaženje CAPTCHA, anti-bot zaštita ni skrivanje identiteta.
- Koristiti u skladu s pravilima web stranice i važećim zakonima.

## Pokretanje

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config.example.json config.json
python app.py
```

## Konfiguracija

Podesi `config.json`:

- `url`: stranica za provjeru (npr. `https://pinkpig.hr/`)
- `status_selector`: CSS selektor elementa gdje očekuješ tekst o dostupnosti
- `available_keywords`: ključne riječi koje znače da je stol slobodan
- `unavailable_keywords`: ključne riječi koje znače da nema mjesta
- `check_interval_min_seconds` i `check_interval_max_seconds`: raspon između provjera
- `notify_cooldown_minutes`: minimalni razmak između ponovnih notifikacija
- `telegram`, `email`, `webhook`: jedan ili više kanala za dojavu

## Savjet za Pink Pig

Ako ne znaš koji je pravi `status_selector`, privremeno stavi `body` (kao u primjeru), pokreni skriptu i pregledaj ispis `Status tekst` u konzoli. Zatim suzi selektor na konkretan dio stranice (npr. widget za rezervacije) kako bi provjera bila točnija.
