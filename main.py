import json
import os
import random
import time
from google import genai
import streamlit as st

PLIK_BAZY = "baza.json"
MODEL_AI = "gemini-3.8-flash"
COOLDOWN_SLOWA = 10

def ujednolic_baze(dane):
    unikalne = {}
    scalono_licznik = 0

    for wpis in dane:
        znak = wpis["hanzi"].strip()
        wpis["hanzi"] = znak
        if "ostatnio" not in wpis:
            wpis["ostatnio"] = 0

        if znak not in unikalne:
            unikalne[znak] = wpis
        else:
            scalono_licznik += 1
            istniejacy = unikalne[znak]

            # 1. Łączymy znaczenia, jeśli są różne
            stare_znaczenia = [z.strip() for z in istniejacy["znaczenie"].split("/")]
            nowe_znaczenia = [z.strip() for z in wpis["znaczenie"].split("/")]
            for nz in nowe_znaczenia:
                if nz and nz not in stare_znaczenia:
                    stare_znaczenia.append(nz)
            istniejacy["znaczenie"] = " / ".join(stare_znaczenia)

            # 2. Łączymy pinyin, jeśli zapisano inny wariant (np. shéi vs shuí)
            stare_pinyin = [p.strip() for p in istniejacy["pinyin"].split("/")]
            nowe_pinyin = [p.strip() for p in wpis["pinyin"].split("/")]
            for np_ in nowe_pinyin:
                if np_ and np_ not in stare_pinyin:
                    stare_pinyin.append(np_)
            istniejacy["pinyin"] = " / ".join(stare_pinyin)

            # 3. Bierzemy wyższą wagę trudności i nowszą datę powtórki
            istniejacy["waga"] = max(istniejacy.get("waga", 5), wpis.get("waga", 5))
            istniejacy["ostatnio"] = max(istniejacy.get("ostatnio", 0), wpis.get("ostatnio", 0))

    wynik = list(unikalne.values())
    if scalono_licznik > 0:
        zapisz_baze(wynik)
        st.toast(f"🧹 Ujednolicono bazę: scalono {scalono_licznik} duplikat(y)!", icon="✅")

    return wynik

#wczytanie bazy 
def wczytaj_baze():
    domyslne = [
        {"hanzi": "你好", "pinyin": "nǐ hǎo", "znaczenie": "Cześć", "waga": 1}
    ]
    if not os.path.exists(PLIK_BAZY) or os.path.getsize(PLIK_BAZY) == 0:
        zapisz_baze(domyslne)
        return domyslne

    with open(PLIK_BAZY, "r", encoding="utf-8-sig") as f:
        tresc = f.read().strip()
        if not tresc:
            zapisz_baze(domyslne)
            return domyslne
        dane = json.loads(tresc)
        return ujednolic_baze(dane)


def zapisz_baze(dane):
    with open(PLIK_BAZY, "w", encoding="utf-8") as f:
        json.dump(dane, f, ensure_ascii=False, indent=2)

#losowanie
def wylosuj_slowo():
    slowa = st.session_state.slowka
    historia = st.session_state.historia_sesji
    teraz = time.time()

    limit_historii = min(COOLDOWN_SLOWA, len(slowa) - 1)
    ostatnie_hanzi = historia[-limit_historii:] if limit_historii > 0 else []

    dostepne_slowa = [s for s in slowa if s["hanzi"] not in ostatnie_hanzi]
    if not dostepne_slowa:
        dostepne_slowa = slowa

    wagi_koncowe = []
    for s in dostepne_slowa:
        ostatnio = s.get("ostatnio", 0)
        if ostatnio == 0:
            godziny_temu = 48.0
        else:
            godziny_temu = (teraz - ostatnio) / 3600.0
        mnoznik_czasu = max(0.2, 1.0 + (godziny_temu / 12.0))

        priorytet = (s["waga"] ** 2) * mnoznik_czasu
        wagi_koncowe.append(priorytet)

    wybrane = random.choices(dostepne_slowa, weights=wagi_koncowe, k=1)[0]

    st.session_state.historia_sesji.append(wybrane["hanzi"])
    st.session_state.aktualne_slowo = wybrane
    st.session_state.pokaz_odpowiedz = False
    st.session_state.ai_feedback = ""

def generuj_animacje_kresek(znaki):
    html_code = f"""
    <script src="https://cdn.jsdelivr.net/npm/hanzi-writer@3.5/dist/hanzi-writer.min.js"></script>
    <div id="grid-container" style="display: flex; gap: 15px; justify-content: center; margin-top: 10px;"></div>
    <div style="text-align: center; margin-top: 10px;">
        <button onclick="animujPoKolei()" style="padding: 8px 16px; font-size: 16px; cursor: pointer; border-radius: 8px; border: 1px solid #ccc; background: #f0f2f6;">
            🔄 Powtórz animację pisania
        </button>
    </div>
    <script>
        const znaki = "{znaki}".split("");
        const container = document.getElementById("grid-container");
        const writers = [];
        let aktualnyRunId = 0; // Token pilnujący, żeby stare animacje nie wchodziły w paradę

        znaki.forEach((znak, index) => {{
            const div = document.createElement("div");
            div.id = "znak-" + index;
            div.style.border = "1px solid #ddd";
            div.style.borderRadius = "8px";
            div.style.background = "#fff";
            container.appendChild(div);

            const writer = HanziWriter.create("znak-" + index, znak, {{
                width: 140,
                height: 140,
                padding: 5,
                showOutline: true,
                strokeAnimationSpeed: 1,
                delayBetweenStrokes: 250
            }});
            writers.push(writer);
        }});

        function animujPoKolei() {{
            // Zwiększamy ID uruchomienia - wszystkie poprzednie pętle natychmiast przestają być ważne
            aktualnyRunId++;
            const mojeRunId = aktualnyRunId;

            // Zatrzymujemy bieżące rysowanie i czyścimy znaki
            writers.forEach(w => {{
                w.cancelQuiz();
                w.hideCharacter();
            }});

            function rysujNastepny(i) {{
                // Jeśli w międzyczasie kliknięto przycisk ponownie, przerywamy tę starą ścieżkę!
                if (mojeRunId !== aktualnyRunId) return;
                if (i >= writers.length) return;

                writers[i].animateCharacter({{
                    onComplete: function() {{
                        if (mojeRunId !== aktualnyRunId) return;
                        setTimeout(() => {{
                            if (mojeRunId === aktualnyRunId) {{
                                rysujNastepny(i + 1);
                            }}
                        }}, 300);
                    }}
                }});
            }}
            rysujNastepny(0);
        }}

        animujPoKolei();
    </script>
    """
    try:
        st.iframe(html_code, height=220)
    except AttributeError:
        st.components.v1.html(html_code, height=220)

#interfejs
st.set_page_config(page_title="Nauka Chińskiego", page_icon="🀄", layout="centered")
st.title("🀄 Inteligentne Fiszki – Chiński")

if "slowka" not in st.session_state:
    st.session_state.slowka = wczytaj_baze()
if "historia_sesji" not in st.session_state:
    st.session_state.historia_sesji = []
if "ai_feedback" not in st.session_state:
    st.session_state.ai_feedback = ""

with st.sidebar:
    st.header("⚙️ Ustawienia AI")
    api_key = st.text_input("Wklej swój klucz Gemini API:", type="password")
    st.caption(f"Model: `{MODEL_AI}`")

    st.divider()
    if st.button("🔄 Odśwież bazę z pliku JSON"):
        st.session_state.slowka = wczytaj_baze()
        st.session_state.historia_sesji = []
        wylosuj_slowo()
        st.rerun()

    st.subheader("📊 Twoje słówka i wagi")
    for s in st.session_state.slowka:
        st.write(f"**{s['hanzi']}** ({s['znaczenie']}) – trudność: {s['waga']}/6")

if "aktualne_slowo" not in st.session_state:
    wylosuj_slowo()

slowo = st.session_state.aktualne_slowo

st.markdown("---")
st.subheader("Przetłumacz i przypomnij sobie znak:")
st.markdown(f"# 🇵🇱 {slowo['znaczenie']}")

if not st.session_state.pokaz_odpowiedz:
    if st.button("👁️ Pokaż znak, Pinyin i animację kresek", use_container_width=True):
        st.session_state.pokaz_odpowiedz = True
        st.rerun()
else:
    st.markdown(
        f"<h2 style='text-align: center; color: #ff4b4b;'>{slowo['pinyin']}</h2>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<h1 style='text-align: center; font-size: 70px;'>{slowo['hanzi']}</h1>",
        unsafe_allow_html=True,
    )

    st.caption("Kolejność i kierunek pisania kresek:")
    generuj_animacje_kresek(slowo["hanzi"])

    st.write(f"### Jak dobrze znasz to słowo? (Aktualna waga: {slowo['waga']}/6)")
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🔴 Nie umiem (+1)", use_container_width=True):
            slowo["waga"] = min(6, slowo["waga"] + 1)
            slowo["ostatnio"] = time.time()
            zapisz_baze(st.session_state.slowka)
            wylosuj_slowo()
            st.rerun()
    with col2:
        if st.button("🟡 Poćwiczmy (bez zmian)", use_container_width=True):
            slowo["ostatnio"] = time.time()
            zapisz_baze(st.session_state.slowka)
            wylosuj_slowo()
            st.rerun()
    with col3:
        if st.button("🟢 Umiem! (-1)", use_container_width=True):
            slowo["waga"] = max(1, slowo["waga"] - 1)
            slowo["ostatnio"] = time.time()
            zapisz_baze(st.session_state.slowka)
            wylosuj_slowo()
            st.rerun()

st.markdown("---")
st.subheader("🤖 Trener AI: Ułóż zdanie z tym słowem")
etykieta_pola = (
    f"Napisz zdanie po chińsku używając słowa '{slowo['hanzi']}' ({slowo['znaczenie']}):"
    if st.session_state.pokaz_odpowiedz
    else f"Napisz zdanie po chińsku używając słowa oznaczającego '{slowo['znaczenie']}':"
)
zdanie_uzytkownika = st.text_input(etykieta_pola)

if st.button("Sprawdź moje zdanie ✨"):
    if not api_key:
        st.warning("Najpierw wklej swój klucz API w panelu po lewej stronie!")
    elif not zdanie_uzytkownika:
        st.warning("Wpisz najpierw jakieś zdanie po chińsku!")
    else:
        with st.spinner("Nauczyciel AI analizuje Twoje zdanie..."):
            try:
                client = genai.Client(api_key=api_key)
                prompt = f"""
                Jesteś przyjaznym nauczycielem języka chińskiego (mandaryńskiego).
                Uczeń miał za zadanie ułożyć zdanie ze słowem: "{slowo['hanzi']}" (znaczenie: {slowo['znaczenie']}).
                Uczeń napisał: "{zdanie_uzytkownika}".

                Oceń krótko po polsku:
                1. Czy zdanie jest poprawne gramatycznie i czy użyto właściwego słowa?
                2. Czy brzmi naturalnie dla native speakera?
                3. Jeśli są błędy, podaj poprawioną wersję (Hanzi + Pinyin + polskie tłumaczenie).
                4. Jeśli jest idealnie, pochwal i podaj ewentualnie jeden naturalny synonim/wariant.
                """
                response = client.models.generate_content(
                    model=MODEL_AI, contents=prompt
                )
                st.session_state.ai_feedback = response.text
            except Exception as e:
                st.error(f"Wystąpił błąd połączenia z AI: {e}")

if st.session_state.ai_feedback:
    st.success("Ocena nauczyciela AI:")
    st.markdown(st.session_state.ai_feedback)