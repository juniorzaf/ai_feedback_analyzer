from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "feedback.db"
AUDIT_LOG = BASE_DIR / "logs" / "audit.jsonl"

st.set_page_config(
    page_title="Analyse des avis clients",
    page_icon="📊", 
    layout="wide"
)

@st.cache_data(ttl=5)
def load_data(db_path: Path) -> pd.DataFrame:
    if not db_path.exists():
        return pd.DataFrame()  # Return an empty DataFrame if the database doesn't exist
    conn = sqlite3.connect(db_path)
    try:
        query = """
        SELECT 
            id, 
            date_avis, 
            canal, texte, 
            sentiment, theme, 
            urgence, 
            resume, 
            modele, 
            traite_le   
        FROM avis_analyses
        ORDER BY id DESC
        """
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()

def load_audit_log(log_path: Path) -> pd.DataFrame:
    if not log_path.exists():
        return pd.DataFrame()
    records = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():  # Ensure the line is not empty
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # Skip lines that are not valid JSON
    if not records:
        return pd.DataFrame()   
    df_audit=pd.DataFrame(records)
    if "analyse" in df_audit.columns:
        df_audit = df_audit.drop (columns=["analyse"])
    return df_audit.iloc [::-1].reset_index(drop=True)

st.title("Tableau de bord - Analyse des avis clients")
st.caption ("Pipeline local : CSV -> Ollama + Pydantic -> Base de données SQLite -> Tableau de bord Streamlit")

if st.sidebar.button("🔄 Rafraîchir les données"):
    st.cache_data.clear()
    st.rerun()

df=load_data(DB_PATH)
if df.empty:
    st.warning(
        f"Aucune donnée trouvée dans '{DB_PATH}'."
         "Veuillez d'abord executer src/pipeline.py ." 
    )
    st.stop()

#Barre latérale pour filtrer les données
st.sidebar.header("Filtres")
sentiments = sorted (df["sentiment"].dropna().unique().tolist())
themes = sorted (df["theme"].dropna().unique().tolist())
urgences = sorted (df["urgence"].dropna().unique().tolist())
canaux= sorted (df["canal"].dropna().unique().tolist())

sel_sentiment= st.sidebar.multiselect("Sentiment", sentiments, default=sentiments)
sel_theme= st.sidebar.multiselect("Thème", themes, default=themes)
sel_urgence= st.sidebar.multiselect("Urgence", urgences, default=urgences)
sel_canal= st.sidebar.multiselect("Canal", canaux, default=canaux)
recherche = st.sidebar.text_input("Recherche mot-clé (résumé ou texte)"). strip ()

filtre = df[
    df["sentiment"].isin(sel_sentiment) 
    & df["theme"].isin(sel_theme)
    & df["urgence"].isin(sel_urgence)
    & df["canal"].isin(sel_canal)
].copy()

if recherche:
    masque=(
        filtre["resume"].str.contains(recherche, case=False, na=False)
        | filtre["texte"].str.contains(recherche, case=False, na=False)
    )
    filtre = filtre[masque]

#Indicateurs clés
col1, col2, col3, col4 = st.columns(4)
total=len(filtre)
nb_urgence= int(filtre ["urgence"].str.lower().isin(["élevée", "haute"]).sum())
#nb_positif= int(filtre ["sentiment"].str.lower().str.startswith("pos").sum())
nb_negatif= int(filtre ["sentiment"].str.lower().str.startswith("neg").sum())
taux_negatif= round((nb_negatif/total)*100,2) if total>0 else 0

col1.metric("Avis filtrés", total)
col2.metric("Avis urgents", nb_urgence)
col3.metric("Avis négatifs", nb_negatif)
col4.metric("Taux d'avis négatifs", f"{taux_negatif}%")

st.divider ()

#Graphiques de répartitition 
g1, g2 = st.columns(2)
with g1:
    st.subheader("Répartition par sentiment")
    if not filtre.empty:
        st.bar_chart(filtre["sentiment"].value_counts())

with g2:
    st.subheader("Répartition par thème")
    if not filtre.empty:
        st.bar_chart(filtre["theme"].value_counts())

#Section prioritaire
st.subheader("Avis de traitement prioritaire")
urgents_df=filtre[filtre["urgence"].str.lower().isin(["élevée", "haute"])].copy()
if urgents_df.empty:
    st.info("Aucun avis prioritaire à afficher.")
else:
    for _, row in urgents_df.iterrows():
        with st.expander(f"Avis #{row['id']} - {row['theme']} - {row['sentiment']}"):
            st.write (row["texte"])
            st.caption(f"Date: {row['date_avis']} | Modèle: {row['modele']}")

#Tableau complet des avis + export CSV
st.subheader("Détails des avis analysés")
st.dataframe(filtre, use_container_width=True, hide_index=True)

csv_export = filtre.to_csv (index=False).encode("utf-8")
st.download_button(
    label="Télécharger la sélection en CSV",
    data=csv_export,
    file_name="avis_filtrés.csv",
    mime="text/csv",
)

#Journal d'audit

with st.expander("Journal d'audit des analyses"):
    df_audit = load_audit_log(AUDIT_LOG)
    if df_audit.empty:
        st.info("Aucun événement d'audit à afficher.")
    else:
        st.dataframe(df_audit, use_container_width=True, hide_index=True)