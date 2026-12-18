import os
import json
import requests 
from dotenv import load_dotenv

load_dotenv()

#-- 1. Pegar o token (o mesmo que você ja fez no testar_token.py)

resposta_token = requests.post(
    os.getenv("DATASPHERE_TOKEN_URL"),
    data = {"grant_type": "client_credentials"},
    auth = (os.getenv("DATASPHERE_CLIENT_ID"),
    os.getenv("DATASPHERE_CLIENT_SECRET")),
    timeout=60,
)

token = resposta_token.json()["access_token"]

#--- 2. Monstar o endereço da consulta ---
tenant = os.getenv("DATASPHERE_TENANT_URL")
space = os.getenv("DATASPHERE_SPACE")
modelo = os.getenv("DATASPHERE_ASSET")

url = f"{tenant}/api/v1/datasphere/consumption/analytical/{space}/{modelo}/{modelo}"

resposta = requests.get(
    url,
    headers = {"Authorization": f"Bearer {token}",
    "Accept": "application/json"},
    params = {"$top": 3},
    timeout=300,
)

print("Status:", resposta.status_code)
linhas = resposta.json()["value"]
print(json.dumps(linhas, indent=2, 
ensure_ascii=False))
