# 🏥 AI Hospital Receptionist

Natural voice-powered AI receptionist for hospital appointment booking.

## Features

- 🗣️ Natural conversation like ChatGPT
- 🤖 AI-powered with OpenAI GPT-3.5
- 📊 Google Sheets integration
- 🔊 Text-to-speech output
- 🎤 Speech recognition (English & Bangla)
- 📅 Smart date parsing

## Setup
```bash
# Clone repository
git clone https://github.com/YOUR-USERNAME/ai-hospital-receptionist.git
cd ai-hospital-receptionist

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Setup environment
cp .env.example .env
# Edit .env and add your OpenAI API key

# Add service_account.json for Google Sheets

# Run
streamlit run ai_receptionist.py
```

## Technologies

- Streamlit
- OpenAI GPT-3.5
- Google Sheets API
- gTTS
- SpeechRecognition
