import streamlit as st
import base64
import json
import os
import requests
import openai
from pathlib import Path

# --- Page config ---
st.set_page_config(page_title="Clinical Triage Assistant", page_icon="🏥", layout="centered")

# Title panel. st.html removes inline SVG, so the drawing goes in as an image.
here = Path(__file__).parent
clipboard = base64.b64encode((here / "clipboard.svg").read_bytes()).decode()
st.html((here / "header.html").read_text(encoding="utf-8").replace("CLIPBOARD_IMAGE", clipboard))
st.caption("🔒 What you enter is sent to an AI model to get an answer. Don't enter real patient details.")

# --- AI model settings ---
def get_setting(name, default=""):
    """Read a setting from the environment, or else from Streamlit secrets."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:  # no secrets file, e.g. on a local run
        return default

# Works with any service that has an OpenAI-compatible API
API_KEY = get_setting("AI_API_KEY")
BASE_URL = get_setting("AI_BASE_URL", "https://api.groq.com/openai/v1")
MODEL = get_setting("AI_MODEL", "openai/gpt-oss-120b")

# --- Load real symptoms from OpenFDA ---
@st.cache_data
def load_symptoms():
    try:
        url = "https://api.fda.gov/drug/event.json?count=patient.reaction.reactionmeddrapt.exact&limit=50"
        r = requests.get(url, timeout=5)
        data = r.json()
        return [item["term"].title() for item in data["results"]]
    except:
        return ["Fever", "Cough", "Fatigue", "Chest Pain", "Shortness of Breath", "Headache", "Nausea"]

symptoms_list = load_symptoms()

# --- Tools ---
def ask_model(prompt):
    """Send a prompt to the AI model. Shows a message and returns an empty string if it can't answer."""
    if not API_KEY:
        st.error("No AI key is set. Add AI_API_KEY to the app's secrets.")
        return ""
    try:
        client = openai.OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120)
        response = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
        return response.choices[0].message.content or ""
    except openai.AuthenticationError:
        st.error("The AI service rejected the key. Check AI_API_KEY in the app's secrets.")
    except openai.RateLimitError:
        st.warning("The AI service's usage limit has been reached. Please try again later.")
    except openai.NotFoundError:
        st.error(f"The AI model {MODEL} isn't available. If it's still downloading, try again in a few minutes.")
    except openai.APIConnectionError:
        st.error("Couldn't reach the AI service. Please try again in a minute.")
    except openai.APIError:
        st.error("The AI service couldn't answer. Please try again in a minute.")
    return ""

def guess_disease(symptoms):
    return ask_model(f"""You are a medical AI assistant.
Given these symptoms: {symptoms}
List the top 3 most likely conditions, each with:
- condition: name
- likelihood: high/medium/low
- matching_symptoms: list
- next_step: recommended action
Reply ONLY with a valid JSON array, no extra text.""")

def triage_patient(description):
    return ask_model(f"""Triage this patient: {description}
Return ONLY valid JSON with keys:
- urgency: immediate/urgent/semi-urgent/non-urgent
- reasoning: string
- care_setting: ER/GP/Telehealth/Home care
- red_flags: list of warning signs present""")

def assess_vitals(vitals):
    return ask_model(f"""Assess these vitals: {vitals}
Return ONLY valid JSON array, each item with keys:
- vital, value, status (normal/warning/critical), note""")

# --- UI ---
tab1, tab2, tab3 = st.tabs(["Symptom Checker", "Vitals Assessor", "Full Triage"])

# Tab 1: Symptom Checker
with tab1:
    st.subheader("Symptom checker")
    selected = st.multiselect("Select symptoms", symptoms_list)
    extra = st.text_input("Any other symptoms not listed?")
    age = st.slider("Patient age", 1, 100, 35)
    sex = st.radio("Sex", ["Male", "Female", "Other"], horizontal=True)

    all_symptoms = ", ".join(selected + ([extra.strip()] if extra.strip() else []))
    clicked = st.button("Analyse symptoms", key="sym")
    if clicked and not all_symptoms:
        st.warning("Select or type at least one symptom first.")
    elif clicked:
        query = f"Age {age}, {sex}. Symptoms: {all_symptoms}"

        with st.spinner("Analysing..."):
            raw = guess_disease(query)
            try:
                clean = raw.replace("```json", "").replace("```", "").strip()
                results = json.loads(clean)
                for r in results:
                    color = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(r.get("likelihood", "").lower(), "⚪")
                    with st.expander(f"{color} {r.get('condition', 'Unknown')} — {r.get('likelihood', '')} likelihood"):
                        st.write("**Matching symptoms:**", ", ".join(r.get("matching_symptoms", [])))
                        st.write("**Recommended next step:**", r.get("next_step", ""))
            except:
                st.write(raw)

# Tab 2: Vitals Assessor
with tab2:
    st.subheader("Vitals assessor")
    col1, col2 = st.columns(2)
    with col1:
        bp = st.text_input("Blood pressure (e.g. 120/80)")
        hr = st.number_input("Heart rate (bpm)", 30, 250, 75)
        temp = st.number_input("Temperature (°C)", 34.0, 42.0, 37.0, step=0.1)
    with col2:
        spo2 = st.number_input("SpO2 (%)", 50, 100, 98)
        rr = st.number_input("Respiratory rate", 5, 60, 16)

    if st.button("Assess vitals", key="vit"):
        bp_str = f"BP {bp.strip()}, " if bp.strip() else ""
        vitals_str = f"{bp_str}HR {hr}bpm, Temp {temp}°C, SpO2 {spo2}%, RR {rr}"
        with st.spinner("Assessing..."):
            raw = assess_vitals(vitals_str)
            try:
                clean = raw.replace("```json", "").replace("```", "").strip()
                items = json.loads(clean)
                for item in items:
                    status = item.get("status", "normal").lower()
                    color = {"critical": "🔴", "warning": "🟡", "normal": "🟢"}.get(status, "⚪")
                    st.write(f"{color} **{item.get('vital')}** — {item.get('value')} — {item.get('note')}")
            except:
                st.write(raw)

# Tab 3: Full Triage
with tab3:
    st.subheader("Full triage")
    case = st.text_area("Describe the patient case in full", height=150,
                         placeholder="e.g. 52-year-old woman, sudden severe headache, stiff neck, sensitive to light...")

    clicked = st.button("Run triage", key="tri")
    if clicked and not case.strip():
        st.warning("Describe the patient case first.")
    elif clicked:
        with st.spinner("Triaging..."):
            raw = triage_patient(case)
            try:
                clean = raw.replace("```json", "").replace("```", "").strip()
                result = json.loads(clean)
                urgency = result.get("urgency", "unknown").upper()
                colors = {"IMMEDIATE": "🔴", "URGENT": "🟠", "SEMI-URGENT": "🟡", "NON-URGENT": "🟢"}
                st.metric("Urgency", f"{colors.get(urgency, '⚪')} {urgency}")
                st.info(f"**Recommended care:** {result.get('care_setting')}")
                st.write("**Reasoning:**", result.get("reasoning"))
                flags = result.get("red_flags", [])
                if flags:
                    st.warning("**Red flags detected:** " + ", ".join(flags))
            except:
                st.write(raw)

st.divider()
st.caption("⚠️ This tool is for educational purposes only and is not a substitute for professional medical advice.")
