# Importa a biblioteca nativa do Python para acessar
# variáveis de ambiente do sistema operacional.
import os 

# Importa a biblioteca responsável por realizar
# requisições HTTP para APIs e servidores externos.
import requests 

# Importa a função responsável por carregar
# as variáveis armazenadas no arquivo .env.
from dotenv import load_dotenv 

# Carrega as variáveis do arquivo .env para o ambiente.
load_dotenv()

# Recupera a URL do servidor de autenticação do SAP.
token_url = os.getenv("DATASPHERE_TOKEN_URL")

# Recupera o identificador da aplicação OAuth.
CLIENT_ID = os.getenv("DATASPHERE_CLIENT_ID")

# Recupera a chave secreta da aplicação OAuth.
CLIENT_SECRET = os.getenv("DATASPHERE_CLIENT_SECRET")  

# Realiza uma requisição HTTP do tipo POST
# para solicitar um token de acesso ao SAP.
resposta = requests.post(

     # Endereço do servidor de autenticação.
    token_url,

    # Define o tipo de autenticação OAuth 2.0.
    data = {"grant_type": "client_credentials"},

    # Envia as credenciais para autenticação da aplicação.
        auth = (CLIENT_ID, CLIENT_SECRET),

    # Define o tempo limite de espera da conexão
    # e da leitura da resposta, em segundos.    
        timeout=60
    )

# Exibe o código de status HTTP retornado pelo servidor.
print("Status:", resposta.status_code)

if resposta.status_code != 200:
    print("Erro:", resposta.text[:500])
    raise SystemExit(1)

dados = resposta.json()
print("Etiquetas:", list(dados.keys()))
print("Token:", dados["expires_in"],
 "segundos")

