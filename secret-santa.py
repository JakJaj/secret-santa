
import secrets
import sqlite3
import hmac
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

        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)


def draw_names(names):
    shuffled = names[:]
    rng = secrets.SystemRandom()

    while True:
        rng.shuffle(shuffled)

        if all(
            giver != recipient
            for giver, recipient in zip(names, shuffled)
        ):
            return shuffled


def save_assignments(names, recipients):
    rows = [
        (secrets.token_urlsafe(32), giver, recipient)
        for giver, recipient in zip(names, recipients)
    ]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM assignments")

        conn.executemany("""
            INSERT INTO assignments
            (token, giver, recipient)
            VALUES (?, ?, ?)
        """, rows)

    return rows


def get_recipient(token):
    with sqlite3.connect(DB_PATH) as conn:
        result = conn.execute(
            "SELECT recipient FROM assignments WHERE token = ?",
            (token,)
        ).fetchone()

    return result[0] if result else None

def get_all_assignments():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("""
            SELECT token, giver
            FROM assignments
            ORDER BY giver COLLATE NOCASE
        """).fetchall()

def save_base_url(url):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO app_settings (key, value)
            VALUES ('base_url', ?)
        """, (url,))

def get_base_url():
    with sqlite3.connect(DB_PATH) as conn:
        result = conn.execute("""
            SELECT value FROM app_settings
            WHERE key = 'base_url'
        """).fetchone()

    return result[0] if result else ""

st.set_page_config(
    page_title="Secret Santa",
    page_icon="🎅",
    layout="centered"
)

init_db()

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
        st.success(
            f"Twoja osoba do obdarowania to: 🎁 {recipient}"
        )

        st.warning(
            "Nie pokazuj tego ekranu innym! 😉"
        )

    else:
        st.error(
            "Nie znaleziono losowania dla tego linku. "
            "Możliwe, że wykonano nowe losowanie "
            "albo baza danych nie jest dostępna."
        )

    st.stop()

try:
    ADMIN_PASSWORD = st.secrets["admin_password"]
except Exception:
    ADMIN_PASSWORD = None


st.title("🎅 Secret Santa")


if not ADMIN_PASSWORD:

    st.error("Nie skonfigurowano hasła administratora.")

    st.code(
        'admin_password = "TWOJE_HASLO"',
        language="toml"
    )

    st.stop()

if not st.session_state.get("logged_in", False):

    st.subheader("🔐 Panel administratora")

    password = st.text_input(
        "Podaj hasło",
        type="password",
        placeholder="Hasło administratora"
    )

    if st.button("Zaloguj", type="primary"):

        if hmac.compare_digest(
            password,
            str(ADMIN_PASSWORD)
        ):

            st.session_state["logged_in"] = True
            st.rerun()

        else:
            st.error("Nieprawidłowe hasło!")

    st.stop()

with st.sidebar:

    st.success("Zalogowano jako administrator")

    if st.button("Wyloguj"):

        st.session_state["logged_in"] = False
        st.rerun()


st.write(
    "Zarządzaj losowaniem i prywatnymi linkami uczestników."
)

st.subheader("1. Adres aplikacji")

base_url = st.text_input(
    "Publiczny adres aplikacji Streamlit",
    value=get_base_url(),
    placeholder="https://twoja-aplikacja.streamlit.app",
    help="Adres jest zapisywany w bazie, aby nie trzeba było wpisywać go ponownie."
)

# Zapis adresu po zmianie
if base_url.strip().startswith(("https://", "http://")):
    save_base_url(base_url.strip().rstrip("/"))

st.subheader("2. Uczestnicy")

names_text = st.text_area(
    "Jedna osoba w każdej linii",
    placeholder="Ala\nBartek\nCelina\nDawid",
    height=180
)


if st.button(
    "🎲 Wylosuj i wygeneruj linki",
    type="primary"
):

    names = [
        line.strip()
        for line in names_text.splitlines()
        if line.strip()
    ]

    if len(names) < 2:

        st.error("Potrzebujesz co najmniej 2 uczestników.")

    elif len({
        name.casefold() for name in names
    }) != len(names):

        st.error("Każdy uczestnik musi mieć unikalne imię/nazwę.")

    elif not base_url.strip().startswith(
        ("https://", "http://")
    ):

        st.error("Podaj poprawny adres aplikacji.")

    else:

        recipients = draw_names(names)

        save_assignments(names, recipients)

        save_base_url(base_url.strip().rstrip("/"))

        st.success(
            "🎉 Losowanie zakończone! Linki zapisano w bazie danych."
        )

        st.rerun()

st.divider()

st.subheader("3. Zapisane linki uczestników")

saved_assignments = get_all_assignments()
current_base_url = get_base_url()

if saved_assignments and current_base_url:

    st.success(
        f"Zapisane losowanie: {len(saved_assignments)} uczestników."
    )

    st.info(
        "Linki są pobierane bezpośrednio z bazy danych. "
        "Możesz zamknąć stronę i wrócić do nich później."
    )

    for saved_token, giver in saved_assignments:

        link = (
            current_base_url
            + "/?"
            + urlencode({"token": saved_token})
        )

        st.text_input(
            f"Link dla: {giver}",
            value=link,
            key=f"saved_link_{saved_token}"
        )

elif saved_assignments:

    st.warning(
        "Losowanie istnieje, ale brakuje adresu aplikacji. "
        "Uzupełnij go powyżej."
    )

else:

    st.info(
        "Nie ma jeszcze żadnego losowania. "
        "Dodaj uczestników i wykonaj pierwsze losowanie."
    )

st.divider()

st.caption(
    "Secret Santa 🎅 | Prywatne losowanie prezentów"
)
