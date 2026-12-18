"""
servir.py — Abre a tela de conferência (painel/index.html) lendo a API de api/v1/.

Por que precisa disso: o navegador não deixa um HTML aberto direto do disco (file://) ler outros
arquivos. Este script sobe um servidor local só na sua máquina e abre o navegador.

Uso (de dentro de backend/):
    python scripts\\servir.py              # http://localhost:8000/painel/
    python scripts\\servir.py --porta 8011
Para parar: Ctrl+C no terminal.
"""
import argparse
import functools
import http.server
import sys
import threading
import webbrowser
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PROJETO = Path(__file__).resolve().parents[2]


class SemCache(http.server.SimpleHTTPRequestHandler):
    """Sempre entrega a versão mais nova dos JSONs (sem cache do navegador)."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass  # terminal limpo


def main() -> None:
    a = argparse.ArgumentParser(description="Tela de conferência do Fast Start")
    a.add_argument("--porta", type=int, default=8000)
    porta = a.parse_args().porta

    handler = functools.partial(SemCache, directory=str(PROJETO))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", porta), handler)
    url = f"http://localhost:{porta}/painel/"
    print(f"Tela de conferência em {url}  (Ctrl+C para parar)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor parado.")


if __name__ == "__main__":
    main()
