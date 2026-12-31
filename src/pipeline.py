from __future__ import annotations
import csv
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
import ollama
from pydantic import BaseModel, Field, ValidationError

BASE_DIR = Path(__file__).resolve().parent.parent 
CSV_PATH = BASE_DIR / "data" / "avis_clients.csv"
DB_PATH = BASE_DIR / "data" / "feedback.db"
AUDIT_LOG=BASE_DIR / "logs" / "audit.jsonl"
MODEL_NAME = "llama3.2"

class AnalyseAvis(BaseModel):
    sentiment: Literal["positif", "neutre", "negatif"]
    theme: Literal[
        "livraison", 
        "facturation", 
        "technique", 
        "service_client", 
        "produit", 
        "suggestion"
        ]
    urgence: Literal["faible", "moyenne", "élevée"]
    resume: str = Field(description="Résumé très court en une phrase")

def compute_hash(text: str) -> str:
    """Compute a SHA256 hash of the given text."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()

def init_db (conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS avis_analyses (
            id INTEGER PRIMARY KEY,
            date_avis TEXT,
            canal TEXT,
            texte TEXT NOT NULL,
            texte_hash TEXT NOT NULL UNIQUE,
            sentiment TEXT NOT NULL,
            theme TEXT NOT NULL,
            urgence TEXT NOT NULL,
            resume TEXT NOT NULL,
            modele TEXT NOT NULL,
            traite_le TEXT NOT NULL
        )
        """
    )
    conn.commit()

def append_audit (event: dict) -> None:
    """Append an event to the audit log in JSON Lines format."""
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def analyser_texte (texte: str) -> AnalyseAvis:
    """Analyze the given text using the AI model and return the structured result."""
    try:
        reponse = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system", 
                    "content": (
                        "Tu es un assistant d'analyse de retours clients. "
                        "Classe chaque avis selon le schéma JSON fourni en respectant ces règles d'urgence :\n"
                        "'élevée' : double facturation/paiement, perte financière, colis ouvert/manquant, "
                        "échéance proche manquée, blocage critique ou menace de départ/plainte.\n"
                        "'moyenne' : bug gênant mais contournable, erreur 500 ponctuelle, délai anormal sans échéance critique.\n"
                        "'faible' : avis positif, remarque neutre, suggestion/amélioration.\n"
                        "Réponds uniquement en JSON valide." 
                    ),
                },
                {"role": "user", "content": texte},
            ],
            format=AnalyseAvis.model_json_schema(),
            options={"temperature": 0},
        )
        resultat = AnalyseAvis.model_validate_json(reponse["message"]["content"])
        return resultat
    except ValidationError as e:
        raise ValueError(f"Erreur de validation du schéma JSON: {e}")

def executer_pipeline ()-> None:
    """Main function to execute the pipeline: read CSV, analyze texts, and store results."""
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Le fichier CSV {CSV_PATH} n'existe pas.")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    traites = 0
    ignorés = 0
    erreurs = 0

    try:
        with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                avis_id = int (row ["id"])
                date_avis = row.get("date", "").strip()
                canal = row.get("canal", "").strip()
                texte = row.get("texte", "").strip()
                texte_hash = compute_hash(texte)
                now = datetime.now(timezone.utc).isoformat()

                #Vérification d'importance: si le texte est vide ou déjà analysé, on l'ignore
                existant=conn.execute(
                    "SELECT 1 FROM avis_analyses WHERE texte_hash = ?", 
                    (texte_hash,)   
                ).fetchone()
                if existant:
                    ignorés += 1
                    append_audit(
                        {
                            "ts": now,
                            "avis_id": avis_id,
                            "texte_hash": texte_hash,                                "status": "ignoré",
                            "status": "skipped_duplicate",
                        }
                    )
                    continue

                try:
                    analyse = analyser_texte(texte)
                    conn.execute(
                        """
                        INSERT INTO avis_analyses (
                            id,date_avis, canal, texte, texte_hash, 
                            sentiment, theme, urgence, resume, modele, traite_le
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            avis_id,
                            date_avis,
                            canal,
                            texte,
                            texte_hash,
                            analyse.sentiment,
                            analyse.theme,
                            analyse.urgence,
                            analyse.resume,
                            MODEL_NAME,
                            now,
                        ),
                    )
                    conn.commit()
                    traites += 1
                    print (f"Avis #{avis_id} analysé et inséré avec succès.")
                    append_audit(
                        {
                            "ts": now,
                            "avis_id": avis_id,
                            "texte_hash": texte_hash,
                            "status": "processed",
                            "analyse": analyse.model_dump(),
                        }
                    )
                except (ValidationError, json.JSONDecodeError, Exception) as exc:
                    erreurs += 1
                    print (f"Erreur lors de l'analyse de l'avis #{avis_id}: {exc}")
                    append_audit(
                        {
                        "ts": now,
                        "avis_id": avis_id,
                        "texte_hash": texte_hash,
                        "status": "error",
                        "error": str(exc),
                    }
                )
    finally:
        conn.close()

    print(f"\nTerminé : {traites} avis traités, {ignorés} avis ignorés, {erreurs} erreurs.")

if __name__ == "__main__":
    executer_pipeline()



