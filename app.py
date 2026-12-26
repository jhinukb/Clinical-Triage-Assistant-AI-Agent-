import streamlit as st
import base64
import html
import os
import requests
import openai
from pathlib import Path

import agent
import medicines
from symptoms import is_symptom

# --- Page config ---
st.set_page_config(page_title="Clinical Triage Assistant", page_icon="🏥", layout="centered")

# Title panel. st.html removes inline SVG, so the drawing goes in as an image.
here = Path(__file__).parent
clipboard = base64.b64encode((here / "clipboard.svg").read_bytes()).decode()
st.html((here / "header.html").read_text(encoding="utf-8").replace("CLIPBOARD_IMAGE", clipboard))
st.caption("🔒 What you enter is sent to an AI model to get an answer, and medicine names are looked up in US government databases. Don't enter real patient details.")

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
@st.cache_data(ttl="1d")
def fetch_symptoms():
    url = "https://api.fda.gov/drug/event.json?count=patient.reaction.reactionmeddrapt.exact&limit=50"
    r = requests.get(url, timeout=5)
    r.raise_for_status()
    return [item["term"].title() for item in r.json()["results"] if is_symptom(item["term"])]

def load_symptoms():
    try:
        return fetch_symptoms()
    except Exception:  # errors aren't cached, so the next visit tries again
        return ["Fever", "Cough", "Fatigue", "Chest Pain", "Shortness of Breath", "Headache", "Nausea"]

symptoms_list = load_symptoms()

# --- AI model ---
def ask_model(prompt):
    """Send a prompt to the AI model. Shows a message and returns an empty string if it can't answer."""
    if not API_KEY:
        st.error("No AI key is set. Add AI_API_KEY to the app's secrets.")
        return ""
    try:
        client = openai.OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120)
        response = client.chat.completions.create(model=MODEL, temperature=0,
                                                  messages=[{"role": "user", "content": prompt}])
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

# --- Drug interactions ---
@st.cache_data(ttl="1d", max_entries=300, show_spinner=False)
def look_up(name):
    return medicines.look_up(name)

@st.cache_data(ttl="1d", max_entries=300, show_spinner=False)
def find_labels(ingredient, naming):
    return medicines.find_labels(ingredient, naming=naming)

def check_interactions(names):
    """Check the medicines. Shows a message and returns None if that isn't possible."""
    if names is None:  # the AI couldn't answer, and ask_model has said why
        return None
    if len(names) < 2:
        st.warning("Name at least two medicines to check them together.")
        return None
    try:
        return medicines.check(names[:8], ask_model, look_up, find_labels)
    except (requests.RequestException, ValueError):
        st.error("Couldn't reach the medicine database, so nothing was checked. Please try again in a minute.")
        return None

# --- Showing results ---
LIKELIHOOD_DOTS = {"high": "🔴", "medium": "🟡", "low": "🟢"}
VITAL_DOTS = {"critical": "🔴", "warning": "🟡", "normal": "🟢"}
SEVERITY_DOTS = {"severe": "🔴", "moderate": "🟡"}
URGENCY_COLORS = {"immediate": "red", "urgent": "orange", "semi-urgent": "yellow", "non-urgent": "green"}

def dot(dots, value):
    return dots.get(str(value).strip().lower(), "⚪")

def as_text(value):
    """Lists from the model as "a, b"; anything else as plain text."""
    return ", ".join(map(str, value)) if isinstance(value, list) else str(value or "")

def legend(title, items, note=""):
    spans = "".join(f"<span>{item}</span>" for item in items)
    st.html(f'<div class="legend"><p><b>{title}</b>{spans}</p>' + (f"<p>{note}</p>" if note else "") + "</div>")

def show_emergency(text):
    """Fixed safety check. Shows a warning and returns True if the text names an emergency sign."""
    signs = agent.find_emergency_signs(text)
    if not signs:
        return False
    message = (f"**This could be an emergency: {', '.join(signs)}.** "
               "Call 911 or your local emergency number, or go to the nearest emergency room now. Don't wait for the answer below.")
    if agent.SELF_HARM in signs:
        message += " If you're thinking about suicide, you can call or text 988 in the US at any time, day or night."
    st.error(message, icon="🚨")
    return True

def show_symptoms(result, warned=False):
    if isinstance(result, str):
        st.write(result)
        return
    if result["emergency"] and not warned:
        reason = as_text(result.get("emergency_reason"))
        st.error(f"**This may need emergency care.** {reason} If in doubt, call 911 or your local emergency number.", icon="🚨")
    legend("How likely it is:", ["🔴 High", "🟡 Medium", "🟢 Low"], "Colors show how likely a condition is, not how serious it is.")
    for r in result["conditions"]:
        likelihood = as_text(r.get("likelihood"))
        with st.expander(f"{dot(LIKELIHOOD_DOTS, likelihood)} {r.get('condition', 'Unknown')} — {likelihood} likelihood"):
            st.write("**Matching symptoms:**", as_text(r.get("matching_symptoms")))
            st.write("**Recommended next step:**", as_text(r.get("next_step")))

def show_vitals(results):
    if any(r["status"] == "critical" for r in results):
        st.error("**At least one reading is critical.** Check it again. If it's still critical, or the person feels unwell, get medical help now.", icon="🚨")
    legend("What the colors mean:", ["🔴 Critical", "🟡 Warning", "🟢 Normal"],
           "Ratings use fixed ranges for adults who aren't pregnant, not the AI's opinion.")
    for r in results:
        st.write(f"{dot(VITAL_DOTS, r['status'])} **{r['vital']}** — {r['value']} — {r['note']}")

def show_interactions(result):
    if result["pairs"]:
        legend("What the FDA label says:", ["🔴 Strong warning", "🟡 Warning"],
               "This app picks the color from the label's wording. A yellow warning can still be serious.")
    for r in result["pairs"]:
        with st.container(border=True):
            level = "Strong warning" if r["severity"] == "severe" else "Warning"
            st.write(f"{dot(SEVERITY_DOTS, r['severity'])} **{' + '.join(r['drugs'])}** — {level}")
            if r.get("effect"):
                st.write("**What can happen:**", r["effect"])
            if r.get("advice"):
                st.write("**What to do:**", r["advice"])
            if r["quotes"]:
                with st.expander("Read the FDA label text"):
                    for q in r["quotes"]:
                        st.text(q["quote"])
                        st.caption(f"[FDA label for {q['label']}, {q['section']}]({q['url']})")
    for pair in result["clear"]:
        st.write(f"⚪ **{' + '.join(pair)}** — No warning found in the FDA labels. This doesn't mean it's safe.")
    for item in result["not_checked"]:
        st.warning(f"**{item['name']}** was not checked. {item['reason'].rstrip('?.')}{'?' if item['reason'].endswith('?') else '.'}")
    read_as = [f"{name} = {', '.join(found)}" for name, found in result["ingredients"].items() if found != [name.lower()]]
    if read_as:
        st.caption("Read as: " + "; ".join(read_as))
    st.caption("Source: US FDA medicine labels. The AI only explains them. Labels don't list every interaction, "
               "so always check with a pharmacist, and don't stop a medicine on your own.")

def show_triage(result):
    if isinstance(result, str):
        st.write(result)
        return
    urgency = as_text(result["urgency"]).strip()
    legend("Urgency levels:", ["🔴 Immediate", "🟠 Urgent", "🟡 Semi-urgent", "🟢 Non-urgent"])
    st.html(f'''<div class="banner {URGENCY_COLORS.get(urgency.lower(), "gray")}"><p>Urgency</p>
<p class="level">{html.escape(urgency.upper())}</p>
<p class="care">Recommended care: <b>{html.escape(as_text(result.get("care_setting")))}</b></p></div>''')
    st.write("**Reasoning:**", as_text(result.get("reasoning")))
    if result.get("red_flags"):
        st.warning("**Red flags detected:** " + as_text(result["red_flags"]))

# --- UI ---
agent_tab, symptoms_tab, vitals_tab, drugs_tab, triage_tab = st.tabs([
    ":material/forum: Ask the Agent", ":material/search: Symptoms", ":material/vital_signs: Vitals",
    ":material/pill: Medicines", ":material/assignment: Full Triage"])

# Tab 1: Ask the Agent
with agent_tab:
    st.subheader("Ask the agent")
    st.write("Describe the problem in your own words. The agent picks the right tools and sums up what they find.")
    question = st.text_area("What's going on?", height=150,
                            placeholder="e.g. I take warfarin and started ibuprofen. My heart rate is 112 and I feel dizzy...")

    clicked = st.button("Ask the agent", key="ask", type="primary")
    if clicked and not question.strip():
        st.warning("Describe the problem first.")
    elif clicked:
        warned = show_emergency(question)
        with st.spinner("Choosing tools..."):
            tools = agent.choose_tools(question, ask_model)
        if tools == []:
            st.info("I can only help with symptoms, vitals, medicines and triage. Try describing a health problem.")
        elif tools:
            results, answered = [], True
            for tool, tool_input in tools:
                with st.spinner(f"Running {agent.TOOL_NAMES[tool]}..."):
                    if tool == "check_drug_interactions":
                        names = medicines.read_names(tool_input, ask_model)
                        answered = names is not None
                        result = check_interactions(names)
                    else:
                        result = agent.run_tool(tool, tool_input, ask_model)
                        answered = bool(result)
                if not answered:  # the AI couldn't answer, and ask_model has said why
                    break
                if result:  # otherwise a message has said why the medicines weren't checked
                    results.append((tool, result))
            if results:
                st.caption("Tools used: " + ", ".join(agent.TOOL_NAMES[tool] for tool, _ in results))
            if results and answered:
                with st.spinner("Summing up..."):
                    st.write(agent.summarise(question, results, ask_model))
            show = {"check_symptoms": lambda r: show_symptoms(r, warned), "assess_vitals": show_vitals,
                    "check_drug_interactions": show_interactions, "triage_patient": show_triage}
            # Urgency first
            for tool, result in sorted(results, key=lambda r: r[0] != "triage_patient"):
                st.markdown(f"#### {agent.TOOL_NAMES[tool]}")
                show[tool](result)

# Tab 2: Symptom Checker
with symptoms_tab:
    st.subheader("Symptom checker")
    st.write("Pick symptoms to see the three most likely conditions and what to do next.")
    selected = st.multiselect("Select symptoms", symptoms_list)
    extra = st.text_input("Any other symptoms not listed?")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        age = st.slider("Patient age", 1, 100, 35)
    with col2:
        sex = st.radio("Sex", ["Male", "Female", "Other"], horizontal=True)

    all_symptoms = ", ".join(selected + ([extra.strip()] if extra.strip() else []))
    clicked = st.button("Analyse symptoms", key="sym", type="primary")
    if clicked and not all_symptoms:
        st.warning("Select or type at least one symptom first.")
    elif clicked:
        warned = show_emergency(all_symptoms)
        with st.spinner("Analysing..."):
            symptoms_result = agent.check_symptoms(f"Age {age}, {sex}. Symptoms: {all_symptoms}", ask_model)
        if symptoms_result:
            show_symptoms(symptoms_result, warned)

# Tab 3: Vitals Assessor
with vitals_tab:
    st.subheader("Vitals assessor")
    st.write("Enter an adult's vital signs to see which ones are normal and which need attention.")
    col1, col2 = st.columns(2)
    with col1:
        bp = st.text_input("Blood pressure (e.g. 120/80)")
        hr = st.number_input("Heart rate (bpm)", 30, 250, 75)
        temp = st.number_input("Temperature (°C)", 34.0, 42.0, 37.0, step=0.1, format="%.1f")
    with col2:
        spo2 = st.number_input("SpO2 (%)", 50, 100, 98)
        rr = st.number_input("Respiratory rate", 5, 60, 16)

    clicked = st.button("Assess vitals", key="vit", type="primary")
    if clicked and bp.strip() and not agent.parse_bp(bp):
        st.warning("Enter blood pressure as two numbers, like 120/80, or leave it empty.")
    elif clicked:
        ratings = agent.rate_vitals({"bp": bp, "hr": hr, "temp": temp, "spo2": spo2, "rr": rr})
        show_vitals(ratings)
        with st.spinner("Explaining..."):
            explanation = agent.explain_vitals(ratings, ask_model)
        if explanation:
            st.write("**What this may mean:**", explanation)

# Tab 4: Drug Interaction Checker
with drugs_tab:
    st.subheader("Drug interaction checker")
    st.write("List two or more medicines to see what their official FDA labels say about taking them together.")
    drugs = st.text_input("Medicines, separated by commas", placeholder="e.g. warfarin, ibuprofen")

    names = [name.strip() for name in drugs.split(",") if name.strip()]
    clicked = st.button("Check interactions", key="drug", type="primary")
    if clicked and len(names) < 2:
        st.warning("Enter at least two medicines, separated by commas.")
    elif clicked and len(names) > 8:
        st.warning("Enter up to eight medicines at a time.")
    elif clicked:
        with st.spinner("Checking..."):
            interactions = check_interactions(names)
        if interactions:
            show_interactions(interactions)

# Tab 5: Full Triage
with triage_tab:
    st.subheader("Full triage")
    st.write("Describe a patient case to see how urgent it is and where to get care.")
    case = st.text_area("Describe the patient case in full", height=150,
                         placeholder="e.g. 52-year-old woman, sudden severe headache, stiff neck, sensitive to light...")

    clicked = st.button("Run triage", key="tri", type="primary")
    if clicked and not case.strip():
        st.warning("Describe the patient case first.")
    elif clicked:
        show_emergency(case)
        with st.spinner("Triaging..."):
            triage = agent.triage_patient(case, ask_model)
        if triage:
            show_triage(triage)

st.divider()
st.caption("⚠️ This tool is for educational purposes only and is not a substitute for professional medical advice.")
