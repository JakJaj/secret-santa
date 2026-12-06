
    
  
import secrets
import sqlite3
from pathlib import Path
from urllib.parse import urlencode

import streamlit as st

DB_PATH = Path("secret_santa.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS assignments (
                token TEXT PRIMARY KEY,
                giver TEXT NOT NULL,
                recipient TEXT NOT NULL
            )
        """)


def draw_names(names):
    shuffled = names[:]
    rng = secrets.SystemRandom()
    while True:
        rng.shuffle(shuffled)
        if all(giver != recipient for giver, recipient in zip(names, shuffled)):
            return shuffled


def save_assignments(names, recipients):
    rows = [
        (secrets.token_urlsafe(32), giver, recipient)
        for giver, recipient in zip(names, recipients)
    ]
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM assignments")
        conn.executemany(
            "INSERT INTO assignments (token, giver, recipient) VALUES (?, ?, ?)",
            rows,
        )
    return rows


def get_recipient(token):
    with sqlite3.connect(DB_PATH) as conn:
        result = conn.execute(
            "SELECT recipient FROM assignments WHERE token = ?",
            (token,),
        ).fetchone()
    return result[0] if result else None


st.set_page_config(page_title="Secret Santa", page_icon="🎅")
init_db()

# Odczyt parametru z linku. Obsługuje aktualne i starsze wersje Streamlit.
try:
    token = st.query_params.get("token")
except Exception:
    old_params = st.experimental_get_query_params()
    token_values = old_params.get("token", [])
    token = token_values[0] if token_values else None

if isinstance(token, list):
    token = token[0] if token else None

if token:
    recipient = get_recipient(token)
    st.title("🎅 Secret Santa")
    if recipient:
        st.success("Twoja osoba do obdarowania to:")
        st.header(f"🎁 {recipient}")
        st.write("Miłego obdarowywania! Nie pokazuj tego ekranu innym 😉")
    else:
        st.error(
            "Nie znaleziono losowania dla tego linku. "
            "Możliwe, że losowanie zostało wykonane ponownie albo baza danych "
            "nie jest współdzielona/zachowana pomiędzy uruchomieniami aplikacji."
        )
    st.stop()

st.title("🎅 Secret Santa")
st.write("Wpisz uczestników, wylosuj pary i wyślij każdej osobie jej prywatny link.")

st.subheader("1. Uczestnicy")
names_text = st.text_area(
    "Jedna osoba w każdej linii",
    placeholder="Ala\nBartek\nCelina\nDawid",
    height=180,
)

st.subheader("2. Adres aplikacji")
base_url = st.text_input(
    "Publiczny adres aplikacji Streamlit",
    placeholder="https://twoja-aplikacja.streamlit.app",
    help="Wklej publiczny adres aplikacji, pod którym uczestnicy będą ją otwierać.",
)

if st.button("🎲 Wylosuj i wygeneruj linki", type="primary"):
    names = [line.strip() for line in names_text.splitlines() if line.strip()]

    if len(names) < 2:
        st.error("Potrzebujesz co najmniej 2 uczestników.")
    elif len({name.casefold() for name in names}) != len(names):
        st.error("Każdy uczestnik musi mieć unikalne imię/nazwę.")
    elif not base_url.strip().startswith(("https://", "http://")):
        st.error("Podaj pełny adres aplikacji, zaczynający się od https:// lub http://.")
    else:
        recipients = draw_names(names)
        rows = save_assignments(names, recipients)
        clean_url = base_url.strip().rstrip("/")
        st.session_state["generated_links"] = [
            (giver, f"{clean_url}/?{urlencode({'token': token})}")
            for token, giver, recipient in rows
        ]
        st.success("Losowanie gotowe! Każdy uczestnik ma jedną osobę.")

if "generated_links" in st.session_state:
    st.subheader("3. Linki do wysłania")
    st.warning(
        "Wyślij każdej osobie wyłącznie jej link. Nie wykonuj ponownego losowania, "
        "bo poprzednie linki zostaną unieważnione."
    )
    for giver, link in st.session_state["generated_links"]:
        st.text_input(f"Link dla: {giver}", value=link, key=f"link_{giver}")

st.divider()
st.caption(
    "Aplikacja nie wymaga kont uczestników. Na hostingu baza danych musi być "
    "trwała i wspólna dla wszystkich odwiedzin aplikacji."
)

