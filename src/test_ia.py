from typing import Literal
import ollama
from pydantic import BaseModel, Field

#On définit le format exact que l'IA doit respecter.
class AnalyseAvis (BaseModel):
    sentiment: Literal ["positifs","neutre","negatif"]
    theme: Literal ["Livraison", "facturation", "technique", "service_client", "produit", "suggestion"]
    urgence: Literal ["faible", "moyenne", "élevée"]
    resume: str = Field(description="Résumé très court en une phrase")

#On choisit un avis de test
avis_test=(
    "J'ai été débité deux fois  sur ma carte bancaire pour l'abonnement de décembre."
     "Merci de me rembourser au plus vite."
)


#On envoie l'avis à l'IA  en lui imposant le schéma JSON
reponse=ollama.chat(
    model="llama3.2",
    messages=[
        {"role": "system", 
         "content": ("Tu es un assistant qui analyse les avis clients." 
                     "Analyse le message et réponds uniquement en respectant le schéma JSON fourni. "
         ),
        },
        {"role": "user","content":avis_test},
    ],
    format=AnalyseAvis.model_json_schema(),
    options={"temperature": 0},
)


# On valide et on affiche le résultat propre
resultat=AnalyseAvis.model_validate_json(reponse["message"]["content"])
print("Résultat validé:")
print (resultat.model_dump_json(indent=2))