# AI Feedback Analyzer — Pipeline automatisé d'analyse d'avis clients

Pipeline local et modulaire permettant d'automatiser la **classification, la détection d'urgences et le résumé structuré** de retours clients grâce à un LLM local (**Ollama / Llama 3.2**), avec validation stricte de schéma (**Pydantic**), stockage **SQLite**, journal d'audit et tableau de bord décisionnel (**Streamlit**).

> *(Ajoutez ici une capture d'écran : `![Dashboard](docs/dashboard_preview.png)`)*

## Objectif du projet

Remplacer le tri manuel des tickets et avis clients par une chaîne automatisée fiable, reproductible et 100 % locale (malheursement).

## Approche technique

- **Langage :** Python
- **IA :** Ollama (`llama3.2`) avec `temperature=0` pour des sorties reproductibles
- **Validation de schéma :** Pydantic (`model_json_schema` / `model_validate_json`)
- **Stockage et traçabilité :** SQLite (`feedback.db`) + journal d'audit JSON Lines (`audit.jsonl`) + idempotence via hash `SHA-256`
- **Visualisation :** Streamlit & Pandas

## Architecture du projet

```text
ai_feedback_analyzer/
├── data/
│   ├── avis_clients.csv      
│   └── feedback.db          
├── logs/
│   └── audit.jsonl           
├── src/
│   ├── test_ia.py            
│   ├── pipeline.py           
│   └── dashbord.py          
├── requirements.txt
└── README.md