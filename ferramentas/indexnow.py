#!/usr/bin/env python3
"""Avisa o Bing (e outros motores) por IndexNow das páginas que mudaram no último commit.

Uso: python3 ferramentas/indexnow.py https://dominio.pt [REF_ANTERIOR | tudo]
- "tudo": envia todos os endereços do sitemap.xml (para a primeira vez).
- Lê a chave do ficheiro <chave>.txt na raiz do repositório (tem de estar publicado no site).
- Junta as páginas .html alteradas entre REF_ANTERIOR (por defeito HEAD~1) e HEAD.
- Ignora ficheiros fora do site (ferramentas/, bot/, gerador/, .github/) e páginas de reencaminhamento.
"""
import json, os, re, subprocess, sys, urllib.request

base = sys.argv[1].rstrip("/")
antes = sys.argv[2] if len(sys.argv) > 2 else "HEAD~1"
raiz = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
chaves = [f[:-4] for f in os.listdir(raiz) if re.fullmatch(r"[0-9a-f]{32}\.txt", f)]
if not chaves: sys.exit("IndexNow: sem ficheiro de chave na raiz.")
chave = chaves[0]
if antes == "tudo":
    urls = re.findall(r"<loc>([^<]+)</loc>", open(os.path.join(raiz, "sitemap.xml"), encoding="utf-8").read())[:10000]
    dados = json.dumps({"host": base.split("//")[1], "key": chave, "keyLocation": f"{base}/{chave}.txt", "urlList": urls}).encode()
    pedido = urllib.request.Request("https://api.indexnow.org/indexnow", data=dados, headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(pedido, timeout=30) as resp: print(f"IndexNow: {len(urls)} páginas do sitemap enviadas (HTTP {resp.status})."); sys.exit(0)
r = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", antes, "HEAD", "--", "*.html"], capture_output=True, text=True, cwd=raiz)
if r.returncode: print("IndexNow: diff falhou:", r.stderr.strip()); sys.exit(0)
urls = []
for f in r.stdout.split():
    if f.split("/")[0] in ("ferramentas", "bot", "gerador", ".github") or f.startswith("google"): continue
    try:
        if 'http-equiv="refresh"' in open(os.path.join(raiz, f), encoding="utf-8").read(3000): continue
    except OSError: continue
    caminho = f[:-len("index.html")] if f.endswith("index.html") else f
    urls.append(f"{base}/{caminho}")
urls = sorted(set(urls))[:500]
if not urls: print("IndexNow: nenhuma página mudou."); sys.exit(0)
dados = json.dumps({"host": base.split("//")[1], "key": chave, "keyLocation": f"{base}/{chave}.txt", "urlList": urls}).encode()
pedido = urllib.request.Request("https://api.indexnow.org/indexnow", data=dados, headers={"Content-Type": "application/json; charset=utf-8"})
try:
    with urllib.request.urlopen(pedido, timeout=30) as resp: print(f"IndexNow: {len(urls)} páginas enviadas (HTTP {resp.status}).")
except Exception as e:
    print("IndexNow: falhou —", e)  # nunca parar o resto do trabalho por causa disto
