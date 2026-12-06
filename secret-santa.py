import secrets
import sqlite3
from pathlib import Path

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
    """Zwraca losowe przypisania bez losowania samego siebie."""
    shuffled = names[:]
    rng = secrets.SystemRandom()

    # Dla małej grupy losujemy permutację aż nie będzie samoprzypisań.
    # Działa dla każdej liczby uczestników >= 2.
    while True:
        rng.shuffle(shuffled)
        if all(giver != recipient for giver, recipient in zip(names, shuffled)):
            return shuffled[:]


def save_assignments(names, recipients):
    rows = []
    for giver, recipient in zip(names, recipients):
        token = secrets.token_urlsafe(24)
        rows.append((token, giver, recipient))

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM assignments")
        conn.executemany(
            "INSERT INTO assignments (token, giver, recipient) VALUES (?, ?, ?)",
            rows,
        )
    return rows


def get_recipient(token):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT recipient FROM assignments WHERE token = ?", (token,)
        ).fetchone()
    return row[0] if row else None


init_db()
st.set_page_config(page_title="Secret Santa", page_icon="🎅")
st.title("🎅 Secret Santa")
st.write("Wpisz uczestników, wylosuj pary i wyślij każdej osobie jej prywatny link.")

# Widok uczestnika — otwiera się po wejściu w link z tokenem.
token = st.query_params.get("token")
if token:
    recipient = get_recipient(token)
    if recipient:
        st.success("Twoja osoba do obdarowania to:")
        st.header(f"🎁 {recipient}")
        st.caption("Nie pokazuj tego ekranu innym uczestnikom 😉")
    else:
        st.error("Ten link jest nieprawidłowy albo losowanie zostało zastąpione nowym.")
    st.stop()

st.subheader("1. Lista uczestników")
names_text = st.text_area(
    "Jedna osoba w każdej linii",
    placeholder="Ala\nBartek\nCelina\nDawid",
    height=180,
)

st.subheader("2. Link do aplikacji")
base_url = st.text_input(
    "Publiczny adres aplikacji Streamlit",
    placeholder="https://twoja-aplikacja.streamlit.app",
    help="Wklej adres po opublikowaniu aplikacji. Linki będą prowadzić właśnie pod ten adres.",
)

if st.button("🎲 Wylosuj i wygeneruj linki", type="primary"):
    names = [line.strip() for line in names_text.splitlines() if line.strip()]

    if len(names) < 2:
        st.error("Potrzebujesz co najmniej 2 uczestników.")
    elif len(set(name.casefold() for name in names)) != len(names):
        st.error("Każdy uczestnik musi mieć unikalne imię/nazwę.")
    elif not base_url.strip().startswith(("https://", "http://")):
        st.error("Podaj pełny adres aplikacji, zaczynający się od https:// lub http://.")
    else:
        recipients = draw_names(names)
        rows = save_assignments(names, recipients)
        clean_url = base_url.strip().rstrip("/")
        st.session_state["generated_links"] = [
            (giver, f"{clean_url}/?token={token}") for token, giver, _ in rows
        ]
        st.success("Losowanie gotowe! Każdy uczestnik ma dokładnie jedną osobę.")

if "generated_links" in st.session_state:
    st.subheader("3. Prywatne linki do ręcznego wysłania")
    st.warning(
        "Każdy link jest prywatny — wyślij go tylko wskazanej osobie. "
        "Nie klikaj ponownie losowania, bo poprzednie linki przestaną działać."
    )
    for giver, link in st.session_state["generated_links"]:
        st.text_input(f"Link dla: {giver}", value=link, key=f"link_{giver}")
    st.caption("Możesz skopiować każdy link i wysłać go uczestnikowi np. przez Messenger lub WhatsApp.")

st.divider()
st.caption(
    "Bez kont i logowania. Przypisania są przechowywane w pliku secret_santa.db. "
    "Jeśli wdrażasz aplikację w chmurze, upewnij się, że platforma zachowuje ten plik "
    "pomiędzy restartami."
)

