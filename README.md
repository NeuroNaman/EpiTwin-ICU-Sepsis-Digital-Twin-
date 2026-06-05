# 🧬 EpiTwin — ICU Sepsis Digital Twin

> **Production-grade AI-powered ICU management platform** — real-time sepsis risk prediction, explainable AI, treatment optimisation, and patient phenotyping using LSTM + TFT models.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-green?logo=fastapi)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.x-orange?logo=tensorflow)
![License](https://img.shields.io/badge/License-MIT-purple)

---

## 🎯 What It Does

EpiTwin is a full-stack clinical decision-support platform that:

- **Predicts sepsis risk in real time** using a trained LSTM Digital Twin model (Val AUC 0.92)
- **Ranks all treatment options** using LSTM-based counterfactual simulation
- **Classifies sepsis phenotypes** (α Hyperinflammatory · β Adaptive · γ Renal/Hepatic · δ Coagulopathic)
- **Provides second opinion** — AI vs. doctor treatment comparison with risk delta
- **Explains predictions** with SHAP feature importance (blood pressure, glucose, heart rate, inflammation)
- **Visualises attention weights** from the Temporal Fusion Transformer (TFT) model
- **Generates clinical narratives** via RAG (ChromaDB + Groq LLM)
- **Streams live vitals** via WebSocket to all connected dashboards

---

## 🏗️ Architecture

```
EpiTwin/
├── main.py                   # FastAPI app entry point
├── api/                      # Route handlers
│   ├── simulation_routes.py  # /patient/* endpoints
│   ├── comparison_routes.py  # /compare/* treatment ranking
│   ├── counterfactual_routes.py  # /counterfactual/* what-if
│   ├── subphenotype_routes.py    # /phenotype/* classification
│   ├── tft_routes.py         # /tft/* TFT model
│   ├── second_opinion_routes.py  # /second-opinion/*
│   ├── genai_routes.py       # /genai/* RAG + Groq
│   └── streaming_routes.py   # WebSocket /stream/*
├── ml/                       # ML models and simulators
│   ├── train.py              # LSTM training script
│   ├── train_tft.py          # TFT training script
│   ├── simulator.py          # LSTM inference
│   ├── tft_simulator.py      # TFT inference
│   └── rag_engine.py         # ChromaDB RAG
├── core/                     # Business logic
│   ├── anomaly_detector.py
│   ├── confidence_gate.py
│   ├── explainer.py          # SHAP explanations
│   └── trend_analyzer.py
├── db/                       # SQLAlchemy + SQLite
│   └── database.py
├── models/                   # Trained model weights (git-ignored)
├── frontend/                 # React + Vite UI
│   └── src/
│       ├── pages/            # Dashboard, PatientTwin, Compare, etc.
│       ├── components/       # 3D Digital Twin, Charts, etc.
│       └── store/            # Zustand global state
└── schemas/                  # Pydantic response models
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Clone & Install

```bash
git clone https://github.com/NeuroNaman/EpiTwin-ICU-Sepsis-Digital-Twin-.git
cd EpiTwin-ICU-Sepsis-Digital-Twin-

# Backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac
pip install -r requirements.txt

# Frontend
cd frontend
npm install
cd ..
```

### 2. Configure Environment

```bash
# Create .env in project root
GROQ_API_KEY=your_groq_api_key_here   # Optional — for GenAI/RAG features
ENVIRONMENT=development
SECRET_KEY=your-secret-key
```

> Get a free Groq API key at [console.groq.com](https://console.groq.com)

### 3. Train the Models

```bash
# Train LSTM Digital Twin
python -m ml.train

# Train TFT Interpretable AI (optional, LSTM is fallback)
python -m ml.train_tft
```

### 4. Run

```bash
# Terminal 1 — Backend
venv\Scripts\uvicorn.exe main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

**Open:** [http://localhost:3000](http://localhost:3000)  
**API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

**Login:** `admin` / `adminpass`

---

## 🧠 AI Models

| Model | Purpose | Val AUC | Status |
|-------|---------|---------|--------|
| **LSTM v2** | Sepsis risk prediction & treatment simulation | 0.920 | ✅ Primary |
| **TFT v1** | Interpretable temporal forecasting with attention | 0.920 | ✅ Ready |
| **SHAP** | Feature importance explanations | — | ✅ Real-time |
| **RAG** | Clinical Q&A over patient history | — | ⚠️ Needs Groq key |

**Training data:** 70,785 real ICU samples · 6,435 patients · PhysioNet MIMIC-III derived

---

## 📡 API Endpoints

| Category | Endpoint | Description |
|----------|----------|-------------|
| Auth | `POST /auth/login` | JWT token |
| Patient | `GET /patient/list` | All ICU patients |
| Patient | `GET /patient/{id}/profile` | Full profile + vitals |
| Patient | `GET /patient/{id}/progression` | 12-month LSTM projection |
| Patient | `POST /patient/{id}/observation` | Log vital + anomaly detection |
| Compare | `POST /compare/ranked` | Rank all treatments by LSTM |
| Phenotype | `POST /phenotype/patient/{id}/classify` | α/β/γ/δ classification |
| Second Opinion | `POST /second-opinion/override` | AI vs. doctor comparison |
| TFT | `POST /tft/patient/{id}/simulate` | Interpretable simulation |
| TFT | `POST /tft/patient/{id}/attention` | Attention weight map |
| Explain | `GET /explain/patient/{id}` | SHAP feature importance |
| GenAI | `POST /genai/patient/{id}/ask` | RAG clinical Q&A |
| Stream | `WS /stream/patient/{id}` | Live vital WebSocket |

Full interactive docs at `/docs`

---

## 🖥️ Frontend Pages

| Page | Route | Data Source |
|------|-------|-------------|
| Command Center | `/dashboard` | Real LSTM risk per patient |
| Patient Twin | `/patient/:id` | Live WebSocket + LSTM |
| Phenotype | `/phenotype/:id` | ML classification |
| Treatment Compare | `/compare` | LSTM ranked treatments |
| Counterfactual | `/counterfactual/:id` | What-if simulation |
| Second Opinion | `/second-opinion` | AI vs. doctor |
| AI Transparency | `/insights` | SHAP + TFT attention |
| GenAI Agent | `/genai` | RAG + Groq chat |

---

## ⚙️ Tech Stack

**Backend:** FastAPI · SQLAlchemy · SQLite · TensorFlow/Keras · SHAP · ChromaDB · sentence-transformers · Groq  
**Frontend:** React 19 · Vite · Zustand · Framer Motion · Three.js · Recharts  
**Models:** LSTM · TFT (Temporal Fusion Transformer) · SHAP explainability  
**Deployment:** uvicorn · Docker-ready

---

## 📄 License

MIT License — see [LICENSE](LICENSE)

---

*Built with ❤️ for ICU clinicians — NovaTwin AI*
