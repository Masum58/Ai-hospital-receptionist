# qrchat_voice_textonly.py
from dotenv import load_dotenv
import streamlit as st
import os
import openai
from gtts import gTTS
import tempfile

# Load .env file
load_dotenv()

# OpenAI client
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    st.error("OPENAI_API_KEY not found in .env file")
    st.stop()
client = openai.OpenAI(api_key=OPENAI_API_KEY)

# Streamlit page setup
st.set_page_config(page_title="OpenAI GPT Voice Chat App", layout="centered")
st.header("OpenAI GPT Chat Application (Text → Voice)")

# Initialize chat history
if 'chat_history' not in st.session_state:
    st.session_state['chat_history'] = []

# System prompt
SYSTEM_PROMPT = "You are a helpful assistant that answers questions politely and clearly."

# Function to get GPT response
def get_response(user_question):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for role, text in st.session_state['chat_history']:
        messages.append({"role": "user" if role == "You" else "assistant", "content": text})
    messages.append({"role": "user", "content": user_question})

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",  # or "gpt-4"
        messages=messages,
        temperature=0.7
    )
    return response.choices[0].message.content

# --- Text input from user ---
user_input = st.text_input("Type your question:", key="input")
submit = st.button("Ask the question")

if submit and user_input:
    bot_response = get_response(user_input)

    # Update chat history
    st.session_state['chat_history'].append(("You", user_input))
    st.session_state['chat_history'].append(("Bot", bot_response))

    # Convert AI response to speech
    tts = gTTS(bot_response)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmpfile:
        tts.save(tmpfile.name)
        st.audio(tmpfile.name, format="audio/mp3")

# Display chat history
st.subheader("Chat History")
for role, text in st.session_state['chat_history']:
    st.write(f"{role}: {text}")


