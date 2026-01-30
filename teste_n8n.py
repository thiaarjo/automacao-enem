import requests
import json

# --- COLOQUE SUA URL AQUI ---
WEBHOOK_URL = "http://localhost:5678/webhook-test/gerador-enem" 

payload = {
    "materia": "MATEMATICA",
    "tema": "Teste Rápido",
    "qtd": 1,
    "exemplos": []
}

print("📡 Enviando teste para o n8n...")
try:
    resp = requests.post(WEBHOOK_URL, json=payload)
    print(f"\n🔢 Status Code: {resp.status_code}")
    print(f"📦 Resposta BRUTA:\n{resp.text}")
except Exception as e:
    print(f"❌ Erro: {e}")