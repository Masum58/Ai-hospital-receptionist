import streamlit as st
import speech_recognition as sr
from openai import OpenAI
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from gtts import gTTS
import tempfile
import time
import os
from dotenv import load_dotenv
import base64
from datetime import datetime, timedelta
import json

# ==================== CONFIGURATION ====================
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    st.error("❌ API key missing")
    st.stop()

client_openai = OpenAI(api_key=OPENAI_API_KEY)

# Google Sheets
scope = ["https://spreadsheets.google.com/feeds", 
         "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("service_account.json", scope)
gclient = gspread.authorize(creds)
sheet = gclient.open("Appointments").sheet1

st.set_page_config(page_title="AI Receptionist", page_icon="🏥", layout="wide")

# ==================== SESSION STATE ====================
if 'conversation_history' not in st.session_state:
    st.session_state.conversation_history = []

if 'patient_info' not in st.session_state:
    st.session_state.patient_info = {
        'name': None,
        'phone': None,
        'problem': None,
        'date': None,
        'time': None
    }

if 'conversation_started' not in st.session_state:
    st.session_state.conversation_started = False

if 'appointment_complete' not in st.session_state:
    st.session_state.appointment_complete = False

# ==================== DATE CONVERSION FUNCTION ====================

def convert_to_actual_date(date_text):
    """
    Convert relative dates to actual dates
    
    Examples:
    - "tomorrow" -> "16/11/2024"
    - "today" -> "15/11/2024"
    - "next monday" -> "18/11/2024"
    - "15th November" -> "15/11/2024"
    
    HOW IT WORKS:
    1. Uses OpenAI to parse natural language date
    2. Returns formatted date: DD/MM/YYYY
    """
    
    if not date_text:
        return None
    
    # Get current date for context
    today = datetime.now()
    
    prompt = f"""Today's date is {today.strftime('%d %B %Y')} ({today.strftime('%A')}).

Convert this date expression to DD/MM/YYYY format: "{date_text}"

Examples:
- "tomorrow" -> {(today + timedelta(days=1)).strftime('%d/%m/%Y')}
- "today" -> {today.strftime('%d/%m/%Y')}
- "next week" -> {(today + timedelta(days=7)).strftime('%d/%m/%Y')}
- "Monday" -> (next Monday's date)

Return ONLY the date in DD/MM/YYYY format, nothing else."""

    try:
        response = client_openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=20
        )
        
        converted_date = response.choices[0].message.content.strip()
        
        # Validate format DD/MM/YYYY
        try:
            datetime.strptime(converted_date, '%d/%m/%Y')
            return converted_date
        except:
            # If not valid format, return original
            return date_text
            
    except:
        return date_text

def normalize_time(time_text):
    """
    Normalize time to standard format
    
    Examples:
    - "10 am" -> "10:00 AM"
    - "3:30 pm" -> "03:30 PM"
    - "noon" -> "12:00 PM"
    """
    
    if not time_text:
        return None
    
    prompt = f"""Convert this time to HH:MM AM/PM format: "{time_text}"

Examples:
- "10 am" -> "10:00 AM"
- "3:30 pm" -> "03:30 PM"
- "noon" -> "12:00 PM"
- "evening" -> "06:00 PM"

Return ONLY the time in HH:MM AM/PM format."""

    try:
        response = client_openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=20
        )
        
        return response.choices[0].message.content.strip()
    except:
        return time_text

# ==================== AUDIO FUNCTIONS ====================

def autoplay_audio(file_path):
    """Force audio playback"""
    with open(file_path, "rb") as f:
        data = f.read()
        b64 = base64.b64encode(data).decode()
        
    audio_html = f"""
        <audio autoplay>
            <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
        </audio>
        """
    st.markdown(audio_html, unsafe_allow_html=True)

def speak(text):
    """AI voice output"""
    st.markdown(f"🔊 **AI Speaking:** {text}")
    
    try:
        tts = gTTS(text=text, lang='en', slow=False)
        
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
            temp_path = f.name
            tts.save(temp_path)
        
        autoplay_audio(temp_path)
        st.audio(temp_path, format='audio/mp3')
        
        words = len(text.split())
        duration = (words / 2.5) + 1
        time.sleep(duration)
        
        try:
            os.unlink(temp_path)
        except:
            pass
            
    except Exception as e:
        st.error(f"Audio error: {e}")
        st.info(f"📝 AI says: {text}")

def listen():
    """Listen to user voice"""
    rec = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            st.info("🎤 Listening... Please speak now")
            rec.adjust_for_ambient_noise(source, duration=0.5)
            audio = rec.listen(source, timeout=8, phrase_time_limit=15)
        
        try:
            text = rec.recognize_google(audio, language='en-US')
            return text
        except:
            try:
                text = rec.recognize_google(audio, language='bn-BD')
                return text
            except:
                return None
    except:
        return None

# ==================== AI FUNCTIONS ====================

def get_ai_response(user_message):
    """ChatGPT-style conversation"""
    
    messages = [
        {
            "role": "system", 
            "content": """You are a warm, friendly hospital receptionist.

Goal: Collect appointment info naturally:
- Name
- Phone number  
- Health problem
- Preferred date
- Preferred time

Rules:
1. Natural conversation like ChatGPT
2. Ask ONE thing at a time
3. SHORT responses (2-3 sentences)
4. Be empathetic
5. When all collected, confirm and add "APPOINTMENT_COMPLETE"

Current info: {info}""".format(
                info=str(st.session_state.patient_info)
            )
        }
    ]
    
    for msg in st.session_state.conversation_history[-10:]:
        messages.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    messages.append({
        "role": "user",
        "content": user_message
    })
    
    try:
        response = client_openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            temperature=0.8,
            max_tokens=150
        )
        
        ai_reply = response.choices[0].message.content.strip()
        
        if "APPOINTMENT_COMPLETE" in ai_reply:
            st.session_state.appointment_complete = True
            ai_reply = ai_reply.replace("APPOINTMENT_COMPLETE", "").strip()
        
        return ai_reply
        
    except Exception as e:
        return f"Technical issue: {str(e)}"

def extract_info_from_conversation():
    """
    Extract info from conversation with date/time conversion
    
    IMPORTANT: Converts relative dates to actual dates
    """
    full_convo = "\n".join([
        f"{msg['role']}: {msg['content']}" 
        for msg in st.session_state.conversation_history
    ])
    
    prompt = f"""Extract from this conversation:
- name (full name)
- phone (phone number)
- problem (health issue)
- date (appointment date - keep as mentioned, we'll convert later)
- time (appointment time)

Return JSON format:
{{"name": "...", "phone": "...", "problem": "...", "date": "...", "time": "..."}}

Use null if not mentioned.

Conversation:
{full_convo}"""
    
    try:
        response = client_openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=200
        )
        
        extracted = json.loads(response.choices[0].message.content)
        
        # Update patient info
        for key, value in extracted.items():
            if value and value != "null":
                # Convert date if it's relative
                if key == "date":
                    actual_date = convert_to_actual_date(value)
                    st.session_state.patient_info[key] = actual_date
                # Normalize time
                elif key == "time":
                    normalized_time = normalize_time(value)
                    st.session_state.patient_info[key] = normalized_time
                else:
                    st.session_state.patient_info[key] = value
                
    except Exception as e:
        st.error(f"Extraction error: {e}")

def save_appointment():
    """
    Save to Google Sheet with proper date format
    
    Format: Name | Phone | Problem | Date (DD/MM/YYYY) | Time (HH:MM AM/PM)
    """
    try:
        info = st.session_state.patient_info
        
        row = [
            info.get('name', 'N/A'),
            info.get('phone', 'N/A'),
            info.get('problem', 'N/A'),
            info.get('date', 'N/A'),  # Already converted to DD/MM/YYYY
            info.get('time', 'N/A')   # Already normalized to HH:MM AM/PM
        ]
        
        sheet.append_row(row)
        return True
    except Exception as e:
        st.error(f"Save error: {e}")
        return False

# ==================== MAIN UI ====================

st.title("🏥 AI Hospital Receptionist")
st.markdown("### 💬 Natural Voice Conversation")

# Audio test
with st.sidebar:
    st.subheader("🔊 Audio Test")
    if st.button("Test Speaker", use_container_width=True):
        speak("Testing. Can you hear me?")
        st.success("Audio working!")

# Chat display
st.subheader("Conversation")
chat_container = st.container()

with chat_container:
    for msg in st.session_state.conversation_history:
        if msg["role"] == "assistant":
            st.markdown(f"**🤖:** {msg['content']}")
        else:
            st.markdown(f"**👤:** {msg['content']}")

st.divider()

# Main controls
col1, col2 = st.columns([4, 1])

with col1:
    
    if not st.session_state.conversation_started:
        if st.button("🎬 Start", type="primary", use_container_width=True):
            greeting = "Good morning! Welcome to our hospital. I'm here to help you schedule an appointment. How may I assist you?"
            
            st.session_state.conversation_history.append({
                "role": "assistant",
                "content": greeting
            })
            
            speak(greeting)
            st.session_state.conversation_started = True
            st.rerun()
    
    elif not st.session_state.appointment_complete:
        if st.button("🎤 Speak", type="primary", use_container_width=True):
            
            user_input = listen()
            
            if user_input:
                st.success(f"✅ You: {user_input}")
                
                st.session_state.conversation_history.append({
                    "role": "user",
                    "content": user_input
                })
                
                # Extract and convert dates
                extract_info_from_conversation()
                
                with st.spinner("🤖 Thinking..."):
                    ai_response = get_ai_response(user_input)
                
                st.session_state.conversation_history.append({
                    "role": "assistant",
                    "content": ai_response
                })
                
                speak(ai_response)
                
                if st.session_state.appointment_complete:
                    if save_appointment():
                        st.success("✅ Saved with actual date!")
                        st.balloons()
                
                st.rerun()
            else:
                st.error("❌ Couldn't hear!")
    
    else:
        st.success("🎉 Booked!")
        if st.button("🔄 New", use_container_width=True):
            st.session_state.conversation_history = []
            st.session_state.patient_info = {
                'name': None, 'phone': None, 'problem': None,
                'date': None, 'time': None
            }
            st.session_state.conversation_started = False
            st.session_state.appointment_complete = False
            st.rerun()

with col2:
    if st.button("🔄"):
        st.session_state.conversation_history = []
        st.session_state.patient_info = {
            'name': None, 'phone': None, 'problem': None,
            'date': None, 'time': None
        }
        st.session_state.conversation_started = False
        st.session_state.appointment_complete = False
        st.rerun()

# Sidebar info
with st.sidebar:
    st.subheader("📋 Info (Live)")
    
    info = st.session_state.patient_info
    
    if info['name']:
        st.write(f"**Name:** {info['name']}")
    if info['phone']:
        st.write(f"**Phone:** {info['phone']}")
    if info['problem']:
        st.write(f"**Problem:** {info['problem']}")
    if info['date']:
        st.write(f"**Date:** {info['date']}")  # Shows actual date
    if info['time']:
        st.write(f"**Time:** {info['time']}")  # Shows normalized time
    
    if not any(info.values()):
        st.info("No info yet")
    
    st.divider()
    
    # Today's date reference
    st.caption(f"📅 Today: {datetime.now().strftime('%d/%m/%Y')}")
    st.caption(f"📅 Tomorrow: {(datetime.now() + timedelta(days=1)).strftime('%d/%m/%Y')}")
    
    st.divider()
    
    if st.button("📊 Sheet"):
        try:
            url = f"https://docs.google.com/spreadsheets/d/{sheet.spreadsheet.id}"
            st.markdown(f"[Open]({url})")
        except:
            st.error("Error")

st.markdown("---")
st.caption("🤖 Smart Date Conversion | Natural AI")