# LM Studio Chat — aplikacja GUI

Aplikacja desktopowa do komunikacji z modelami językowymi przez LM Studio.
Obsługuje prompty tekstowe i obrazkowe, streaming odpowiedzi oraz zapis do TXT/PDF.

---

## Wymagania

### 1. Python 3.10+
### 2. Biblioteki Python
Zainstaluj jedną komendą:
pip3 install -r requirements.txt
### 3. LM Studio

---

## Uruchomienie

python3 app.py

---

## Jak używać

1. Uruchom serwer w LM Studio (Local Server → Start Server)
2. W aplikacji kliknij **Połącz** — model zostanie wykryty automatycznie
3. Ustaw **System Prompt** (np. "Jesteś pomocnym asystentem po polsku")
4. Wybierz **Typ promptu**: Tekst lub Obraz
5. Wpisz pytanie / wybierz obraz i kliknij **Wyślij ▶**
6. Odpowiedź pojawia się na bieżąco po prawej stronie
7. Opcjonalnie zapisz wynik: wybierz format (TXT/PDF), zaznacz czy z promptem, kliknij **Zapisz plik...**

---

## Parametry

| Parametr | Opis |
|---|---|
| **Temperatura** | Kreatywność odpowiedzi (0 = deterministyczna, 2 = bardzo losowa) |
| **Max tokenów** | Maksymalna długość odpowiedzi |
| **Z promptem** | Czy zapisywać prompt razem z odpowiedzią do pliku |

---

## Struktura plików


Aplikacja LLM/
├── app.py           # główna aplikacja
├── requirements.txt # zależności Python
├── DejaVuSans.ttf # # czcionka
└── README.md        # ten plik
