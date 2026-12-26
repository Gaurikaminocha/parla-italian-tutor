import json
import os
from datetime import date, timedelta

import streamlit as st
from google import genai
from google.genai import types

FILE = "progress.json"

def load():
    if st.secrets.get("SAVE_LOCAL") and os.path.exists(FILE):
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"days": {}, "mistakes": []}

def save():
    if st.secrets.get("SAVE_LOCAL"):
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)

def clean(text):
    return text.lower().strip(" .!?\"'")

def streak(days):
    day = date.today()
    if str(day) not in days:
        day -= timedelta(days=1)
    count = 0
    while str(day) in days:
        count += 1
        day -= timedelta(days=1)
    return count

if "data" not in st.session_state:
    st.session_state.data = load()
data = st.session_state.data

st.title("🗣️ Parla: AI Italian Tutor")

page = st.sidebar.radio("Page", ["Chat", "My Mistakes Quiz", "Progress", "Flashcards"])
level = st.sidebar.selectbox("Level", ["A1", "A2"])
topic = st.sidebar.selectbox("Topic", ["General", "University", "Food", "Travel"])
streak_box = st.sidebar.empty()
streak_box.metric("🔥 Streak (days)", streak(data["days"]))

if "chat" not in st.session_state:
    st.session_state.client = genai.Client(
        api_key=st.secrets["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=60000),
    )
    st.session_state.messages = list(data.get("chat", []))
    history = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["text"])],
        )
        for m in st.session_state.messages
    ]
    st.session_state.chat = st.session_state.client.chats.create(
        model="gemini-3.1-flash-lite", history=history
    )

if st.sidebar.button("New chat"):
    data["chat"] = []
    save()
    del st.session_state.chat
    st.rerun()

if page == "My Mistakes Quiz":
    if not data["mistakes"]:
        st.info("No mistakes yet. Practise in the chat first.")
    for i, m in enumerate(data["mistakes"]):
        st.write(f"Fix this sentence: **{m['wrong']}**")
        answer = st.text_input("Your answer", key=f"q{i}")
        if answer:
            if clean(answer) == clean(m["right"]):
                st.success("Bravo! Correct.")
                m["fixed"] = True
                save()
            else:
                st.error(f"Not quite. Correct answer: {m['right']}")
    st.stop()

if page == "Progress":
    a, b, c = st.columns(3)
    a.metric("Messages", sum(data["days"].values()))
    b.metric("Mistakes", len(data["mistakes"]))
    c.metric("Fixed", sum(m["fixed"] for m in data["mistakes"]))
    if data["days"]:
        chart = {"Date": list(data["days"]), "Messages": list(data["days"].values())}
        st.bar_chart(chart, x="Date", y="Messages")
    st.stop()

cards = {
    "General": [
        ("ciao", "hello / bye", "👋"), ("grazie", "thank you", "🙏"),
        ("per favore", "please", "🥺"), ("scusa", "sorry", "😔"),
        ("sì", "yes", "✅"), ("no", "no", "❌"),
        ("la casa", "the house", "🏠"), ("l'amico", "the friend", "🤝"),
    ],
    "University": [
        ("lo studente", "the student", "🧑‍🎓"), ("l'esame", "the exam", "📝"),
        ("la lezione", "the lesson", "👩‍🏫"), ("il libro", "the book", "📖"),
        ("la penna", "the pen", "🖊️"), ("il computer", "the computer", "💻"),
        ("la scuola", "the school", "🏫"), ("lo zaino", "the backpack", "🎒"),
    ],
    "Food": [
        ("l'acqua", "water", "💧"), ("il pane", "bread", "🍞"),
        ("la mela", "apple", "🍎"), ("il formaggio", "cheese", "🧀"),
        ("la pizza", "pizza", "🍕"), ("il caffè", "coffee", "☕"),
        ("il latte", "milk", "🥛"), ("il gelato", "ice cream", "🍨"),
    ],
    "Travel": [
        ("il treno", "the train", "🚆"), ("il biglietto", "the ticket", "🎫"),
        ("la stazione", "the station", "🚉"), ("l'aeroporto", "the airport", "🛫"),
        ("l'aereo", "the plane", "✈️"), ("l'autobus", "the bus", "🚌"),
        ("la valigia", "the suitcase", "🧳"), ("la mappa", "the map", "🗺️"),
    ],
}

if page == "Flashcards":
    words = cards[topic]
    i = data.get("card", 0) % len(words)
    italian, english, picture = words[i]
    st.caption(f"Card {i + 1} of {len(words)}")
    st.markdown(f"<div style='font-size:120px'>{picture}</div>", unsafe_allow_html=True)
    st.subheader(italian)
    if st.button("Show meaning"):
        st.info(english)
    if st.button("Next card"):
        data["card"] = i + 1
        save()
        st.rerun()
    st.stop()
instruction = (
    f"You are a friendly Italian tutor. The student's level is {level}. "
    f"The topic is {topic}. Follow the case that matches the message. "
    "If the student writes in Italian: give Feedback in English, then a short Italian Reply, then its English Meaning. "
    "If the student writes an English sentence: give its Italian translation and a short note in English. "
    "If the student asks a question: explain it in simple English with Italian examples. "
    "Put each part in a separate paragraph. "
    "Always end with one last line. If the student's Italian has a mistake, write: "
    "MISTAKE: wrong sentence | corrected sentence "
    "Otherwise write: MISTAKE: none"
)

for message in st.session_state.messages:
    st.chat_message(message["role"]).write(message["text"])

prompt = st.chat_input("Write in Italian or English...")

audio = st.audio_input("🎤 Or speak")
if audio and audio.getvalue() != st.session_state.get("last_audio"):
    st.session_state.last_audio = audio.getvalue()
    try:
        prompt = st.session_state.client.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=[
                types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav"),
                "Write down exactly what is said. Keep grammar mistakes. Reply with only the words.",
            ],
        ).text
    except Exception:
        st.error("Couldn't understand the audio. Please try again.")
    

if prompt:
    st.chat_message("user").write(prompt)
    try:
        reply = st.session_state.chat.send_message(
            prompt,
            config=types.GenerateContentConfig(system_instruction=instruction),
        ).text
        shown = []
        for line in reply.split("\n"):
            plain = line.replace("*", "").replace("`", "").strip()
            if plain.startswith("MISTAKE:"):
                if "|" in plain:
                    wrong, right = plain.replace("MISTAKE:", "").split("|", 1)
                    data["mistakes"].append(
                        {"wrong": wrong.strip(), "right": right.strip(), "fixed": False}
                    )
            else:
                shown.append(line)
        reply = "\n".join(shown)
        st.chat_message("assistant").write(reply)
        st.session_state.messages.append({"role": "user", "text": prompt})
        st.session_state.messages.append({"role": "assistant", "text": reply})
        today = str(date.today())
        data["days"][today] = data["days"].get(today, 0) + 1
        data["chat"] = st.session_state.messages[-20:]
        save()
        streak_box.metric("🔥 Streak (days)", streak(data["days"]))
    except Exception:
        st.error("The AI couldn't reply. Wait a minute and try again.")