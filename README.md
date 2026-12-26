# 🏥 Clinical Triage Assistant — AI Agent

A multi-tool AI agent that classifies patient urgency, suggests differential diagnoses, and assesses abnormal vitals from symptom input. Built with Streamlit, an open-weight AI model, and real-world data from the OpenFDA API.

---

## 🔴 Live Demo

👉 **[Try it here](https://clinicaltriageassistant.streamlit.app/)**

---

## 🧠 What it does

Most AI chatbots just answer one question at a time. This is an **AI agent** — it thinks, picks the right tool, runs it, and summarises the result in plain English. All in one click.

Describe a problem on the **Ask the Agent** tab and the agent chooses the tools, or open a tool's own tab. It has 4 medical tools:

| Tool | What it does |
|---|---|
| 🔍 **Symptom Checker** | Takes symptoms → returns top 3 likely conditions with likelihood and next steps, and warns about possible emergencies |
| 💊 **Drug Interaction Checker** | Flags dangerous medication combinations by severity |
| 📊 **Vitals Assessor** | Identifies abnormal vitals (BP, HR, SpO2, temp) and rates each one with fixed adult ranges |
| 🚨 **Triage Classifier** | Classifies urgency (immediate / urgent / semi-urgent / non-urgent) and recommends care setting |

---

## 🏗️ Architecture

```
User Input (Streamlit UI)
        ↓
Emergency check — fixed rules, no AI
        ↓
Router LLM Call — "which tools should I use?"
        ↓
Tools Run — return structured JSON analysis
        ↓
Summariser LLM Call — rewrites in plain English
        ↓
Result displayed with severity indicators
```

### Safety rules that don't depend on the AI

- **Emergency check:** words such as "chest pain" or "can't breathe" show an emergency warning right away, before the AI answers. The list is based on [MedlinePlus](https://medlineplus.gov/ency/article/001927.htm).
- **Vitals:** ratings use the [NEWS2](https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/) bands, plus the [American Heart Association](https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings) categories for high blood pressure. The AI only explains the result. The ranges are for adults who aren't pregnant.

These rules are for demonstration and haven't been clinically validated.

Real symptom data is pulled from the **OpenFDA API** to populate the symptom selector with clinically reported terms.

---

## 📏 Accuracy

On 45 published example cases with known answers, Full Triage chose the right level of care for **30 (67%)**. It was right for 14 of 15 emergencies, but too cautious with minor problems: only 2 of 15 self-care cases were told to stay home. No clinician has reviewed the cases for this project yet.

[Full results, sources and limits](evaluation/README.md)

---

## 🛠️ Tech Stack

- **LLM** — [gpt-oss-120b](https://console.groq.com/docs/models) via Groq by default (what users type is sent to Groq), or Llama 3.2:1b via [Ollama](https://ollama.com) to keep everything local
- **UI** — [Streamlit](https://streamlit.io)
- **Data** — [OpenFDA API](https://open.fda.gov) (real reported adverse event symptoms)
- **Deployment** — Streamlit Community Cloud, or Docker
- **Language** — Python 3.11

---

## ☁️ Deploy on Streamlit Community Cloud

1. Create an API key at [console.groq.com/keys](https://console.groq.com/keys).
2. At [share.streamlit.io](https://share.streamlit.io), click **Create app** and choose this repository, branch `main`, file `app.py`.
3. Under **Advanced settings**, paste this into **Secrets** with your own key:

```toml
AI_API_KEY = "your-key"
```

4. Click **Save**, then deploy.

Never put the key in the code or commit it to GitHub.

---

## 🚀 Run locally

```bash
git clone https://github.com/jhinukb/Clinical-Triage-Assistant-AI-Agent-.git
cd Clinical-Triage-Assistant-AI-Agent-
pip install -r requirements.txt

AI_API_KEY="your-key" streamlit run app.py
```

App opens at `http://localhost:8501`

To use a local model instead, install [Ollama](https://ollama.com/download) and run:

```bash
ollama pull llama3.2:1b
AI_BASE_URL=http://localhost:11434/v1 AI_MODEL=llama3.2:1b AI_API_KEY=ollama streamlit run app.py
```

A question on the Ask the Agent tab uses at least three AI requests, so it uses up a free plan's daily limit faster than a single tool.

### Settings

Set these as environment variables or Streamlit secrets.

| Setting | Default | What it does |
|---|---|---|
| `AI_API_KEY` | none | Key for the AI service |
| `AI_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible AI service |
| `AI_MODEL` | `openai/gpt-oss-120b` | Model to use |

---

## 🐳 Run with Docker

```bash
# Build
docker build -t triage-assistant .

# Run
docker run -p 8501:8501 triage-assistant
```

The container runs its own Llama model, so it needs no API key. The page opens right away; the model (about 1.3 GB) downloads in the background on first start.

### Docker settings

| Variable | Default | What it does |
|---|---|---|
| `PORT` | `8501` | Port the app listens on (Railway sets this for you) |
| `OLLAMA_MODEL` | `llama3.2:1b` | Ollama model to download and use |

---

## 📁 Project structure

```
├── app.py                  # Streamlit UI
├── agent.py                # Agent: router, tools and fixed safety rules
├── symptoms.py             # Filter for the OpenFDA symptom list
├── header.html             # Title panel and styles
├── clipboard.svg           # Title drawing
├── evaluation/             # Example cases, accuracy results and scoring script
├── tests/                  # Tests (run: pip install pytest && python -m pytest)
├── AI_Agent_Project.ipynb  # Development notebook with agent walkthrough
├── Dockerfile              # Optional Docker config (installs Ollama + Streamlit)
├── start.sh                # Startup script (runs Ollama + pulls model + starts app)
└── requirements.txt        # Python dependencies
```

---

## 💡 Example queries

**Symptom Checker**
> Patient is a 45-year-old male with persistent cough for 3 weeks, night sweats, and unexplained weight loss

**Drug Interaction**
> Patient is on warfarin and wants to start taking ibuprofen

**Vitals**
> BP 160/100, HR 112 bpm, SpO2 91%, temp 38.8°C, RR 24

**Triage**
> 52-year-old woman, sudden severe headache — worst of her life, stiff neck, sensitive to light

---

## ⚠️ Disclaimer

This tool is for **educational and demonstration purposes only**. It is not a substitute for professional medical advice, diagnosis, or treatment. Never use AI-generated medical outputs to make real clinical decisions.

---

## 👩‍💻 Author

**Jhinuk Barman**
Data Analytics Engineer | UC Davis Cancer Center | UCSF Medical Center

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-blue)](https://www.linkedin.com/in/jhinukbarman/)
[![GitHub](https://img.shields.io/badge/GitHub-jhinukb-black)](https://github.com/jhinukb)
