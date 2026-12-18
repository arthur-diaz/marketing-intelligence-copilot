import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL")

if not API_KEY or not MODEL_NAME:
    raise ValueError("Configuration Gemini incomplète.")


client = genai.Client(
    api_key=API_KEY,
    vertexai=False,
    http_options=types.HttpOptions(
        timeout=90_000
    )
)

# Vérification de l'accès au modèle

print(f"Vérification du modèle : {MODEL_NAME}", flush=True)

model = client.models.get(model=MODEL_NAME)

print(f"Modèle accessible : {model.name}", flush=True)
print(f"Actions supportées : {model.supported_actions}")

# Génération

print("Envoi de la requête...", flush=True)

start = time.perf_counter()

response = client.models.generate_content(
    model=MODEL_NAME,
    contents="Réponds uniquement par : Connexion réussie.",
    config=types.GenerateContentConfig(
        max_output_tokens=500,
        thinking_config=types.ThinkingConfig(
            thinking_level="low"
        )
    )
)

elapsed = time.perf_counter() - start

print(f"Temps de réponse : {elapsed:.2f} secondes")
print(response.text)