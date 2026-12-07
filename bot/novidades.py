"""Bot de novidades da Weatherlight para o Discord.

De hora a hora (GitHub Actions) lê o sitemap da loja, descobre produtos que ainda não tinha visto
e publica-os no canal ✨│novidades-wl através de um webhook (segredo DISCORD_WEBHOOK).

- Primeira execução (sem estado): regista todos os produtos existentes e não publica nada.
- Um produto já visto nunca é anunciado outra vez (mesmo que seja escondido e volte).
- Vários produtos novos de uma vez: até 10 por mensagem (limite do Discord).

Os produtos anunciados também entram no site novidades.weatherlightgames.pt (ver bot/pagina.py).

Uso: python3 bot/novidades.py bot/vistos.json [--teste URL ...] [--adicionar URL ...] [--atualizar PADRÃO]
  --atualizar  volta a ler preço e stock dos produtos cujo endereço corresponde ao padrão, em todos os sites
  --teste      publica esses produtos no Discord (e na página) já
  --adicionar  junta esses produtos só à página, sem os publicar no Discord
"""
import gzip, json, os, re, sys, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
from html import unescape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagina

SITE = "https://www.weatherlightgames.pt"
COR = 0x46677A
UA = {"User-Agent": "Mozilla/5.0 (compatible; WeatherlightNovidadesBot/1.0; +https://www.weatherlightgames.pt)", "Accept": "text/html,application/xml;q=0.9,*/*;q=0.8"}
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def get(url):
    """GET com pausas: a loja responde 429 a pedidos muito seguidos."""
    for espera in (0, 15, 45, 90):
        time.sleep(espera or 1)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                b = r.read()
                if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)  # sitemaps .xml.gz
                return b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or espera == 90: raise
            print(f"{e.code} em {url}; nova tentativa daqui a pouco")


def produtos_do_sitemap():
    """Devolve o conjunto de URLs de produtos (segue sitemaps-índice)."""
    vistos, fila, urls = set(), [SITE + "/sitemap.xml"], set()
    while fila:
        sm = fila.pop()
        if sm in vistos: continue
        vistos.add(sm)
        txt = get(sm)
        try:
            root = ET.fromstring(txt.lstrip("\ufeff \r\n\t"))
        except ET.ParseError:
            sys.exit(f"Sitemap {sm} não veio em XML. Início da resposta: {txt[:300]!r}")
        for loc in root.iter(NS + "loc"):
            u = (loc.text or "").strip()
            if root.tag.endswith("sitemapindex"):
                if "product" in u.rsplit("/", 1)[-1]: fila.append(u)  # só os sitemaps de produtos
            elif "/product/" in u:
                urls.add(u.split("?")[0].rstrip("/"))
    return urls


def dados_produto(url):
    """Nome, preço, imagem e disponibilidade a partir do JSON-LD (Product) da página."""
    html = get(url)
    d = {"url": url, "nome": None, "preco": None, "imagem": None, "imagens": [], "marca": None, "gtin": None, "stock": None}
    # a 1.ª foto do site é a do og:image (miniatura "thumb/"); o JSON-LD às vezes começa na 2.ª
    m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    if m: d["imagens"].append(unescape(m.group(1)).replace("/media/images/thumb/", "/media/images/"))
    for bloco in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        try:
            j = json.loads(bloco.strip())
        except Exception:
            continue
        for x in (j if isinstance(j, list) else j.get("@graph", [j])):
            if isinstance(x, dict) and x.get("@type") == "Product":
                d["nome"] = x.get("name")
                img = x.get("image")
                img = img if isinstance(img, list) else [img.get("url") if isinstance(img, dict) else img]
                d["imagens"] += [u for u in img if isinstance(u, str) and u]
                br = x.get("brand")
                d["marca"] = br.get("name") if isinstance(br, dict) else br
                d["gtin"] = x.get("gtin13") or x.get("gtin")
                of = x.get("offers") or {}
                of = of[0] if isinstance(of, list) else of
                d["preco"] = of.get("price")
                d["stock"] = (of.get("availability") or "").rsplit("/", 1)[-1]
    if not d["nome"]:
        m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
        d["nome"] = unescape(m.group(1)) if m else url.rsplit("/", 1)[-1]
    vistos = set()
    d["imagens"] = [u for u in d["imagens"] if not (u.rsplit("/", 1)[-1] in vistos or vistos.add(u.rsplit("/", 1)[-1]))]
    d["imagem"] = d["imagens"][0] if d["imagens"] else None
    return d


def preco_txt(p):
    try:
        return f"{float(p):.2f} €".replace(".", ",")
    except (TypeError, ValueError):
        return None


def embed(d):
    e = {"title": d["nome"][:256], "url": d["url"] + "?utm_source=discord&utm_medium=bot&utm_campaign=novidades", "color": COR,
         "footer": {"text": "Weatherlight Games & Collectibles · Évora"}}
    campos = []
    if preco_txt(d["preco"]): campos.append({"name": "Preço", "value": preco_txt(d["preco"]), "inline": True})
    if d["stock"] == "OutOfStock": campos.append({"name": "Estado", "value": "Esgotado", "inline": True})
    if campos: e["fields"] = campos
    if d["imagem"]: e["thumbnail"] = {"url": d["imagem"]}  # miniatura à direita (mais pequena que "image")
    return e


def publicar(webhook, produtos):
    for i in range(0, len(produtos), 10):
        lote = produtos[i:i + 10]
        texto = "✨ **Acabou de chegar à Weatherlight!**" if len(lote) == 1 else f"✨ **{len(lote)} novidades acabaram de chegar à Weatherlight!**"
        corpo = json.dumps({"username": "Weatherlight Novidades", "content": texto,
                            "embeds": [embed(d) for d in lote],
                            "allowed_mentions": {"parse": []}}).encode()
        req = urllib.request.Request(webhook, data=corpo, headers={**UA, "Content-Type": "application/json"})
        for tentativa in range(3):
            try:
                urllib.request.urlopen(req, timeout=30).read(); break
            except urllib.error.HTTPError as e:
                if e.code == 429 and tentativa < 2: time.sleep(5); continue
                raise
        time.sleep(2)


def catalogo_sets(atuais):
    """Produtos da loja de cada set de bot/sets.json (também os que chegaram antes do site das novidades).
    Guarda-os em bot/sets_produtos.json; as páginas /sets/… juntam-nos aos de dados.json."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    try: sets = json.load(open(os.path.join(aqui, "sets.json")))
    except (FileNotFoundError, ValueError): return
    f = os.path.join(aqui, "sets_produtos.json")
    try: cat = json.load(open(f))
    except (FileNotFoundError, ValueError): cat = []
    ja = {d["url"] for d in cat} | {d["url"] for d in pagina.carregar()}
    falta = sorted(u for u in atuais if u not in ja and any(
        s.get("slug_rx") and re.search(s["slug_rx"], u.rsplit("/", 1)[-1], re.I) for s in sets))
    for u in falta[:25]:  # aos poucos, para não sobrecarregar a loja
        try:
            d = dados_produto(u)
            if d.get("nome"): d["data"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()); cat.append(d)
        except Exception as e: print("Falhou", u, e)
    cat = [d for d in cat if d["url"] in atuais]  # produtos apagados da loja saem
    json.dump(cat, open(f, "w"), ensure_ascii=False, indent=0)
    if falta: print(f"Sets: {min(len(falta), 25)} produtos juntados ({len(falta)} em falta).")


def catalogo_anime(atuais):
    """Produtos de anime da loja (figuras, Blind Boxes, peluches, Model Kits…) para anime.weatherlightgames.pt.
    Guarda bot/anime_produtos.json e publica /anime.json. Junta até 40 produtos novos por passagem e
    volta a ler o stock de 20 dos mais antigos, para o site mostrar só o que está disponível."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    try: cfg = json.load(open(os.path.join(aqui, "anime.json")))
    except (FileNotFoundError, ValueError): return
    f = os.path.join(aqui, "anime_produtos.json")
    try: cat = json.load(open(f))
    except (FileNotFoundError, ValueError): cat = []
    def franquia(texto):
        return next((x["id"] for x in cfg["franquias"] if re.search(x["slug"], texto, re.I)), None)
    exc = re.compile(cfg.get("excluir", "$^"), re.I)
    por_url = {d["url"]: d for d in cat if d["url"] in atuais and not exc.search(d["url"].rsplit("/", 1)[-1]) and not exc.search(d.get("nome") or "")}
    falta = sorted(u for u in atuais if u not in por_url and not exc.search(u.rsplit("/", 1)[-1]) and franquia(u.rsplit("/", 1)[-1]))
    agora = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    for u in falta[:40]:
        try:
            d = dados_produto(u)
            if not d.get("nome") or exc.search(d["nome"]): continue
            d["franquia"] = franquia(u.rsplit("/", 1)[-1]) or next((x["id"] for x in cfg["franquias"] if re.search(x["rx"], d["nome"], re.I)), None)
            d["data"] = d["lido"] = agora
            por_url[u] = d
        except Exception as e: print("Anime: falhou", u, e)
    for d in sorted(por_url.values(), key=lambda d: d.get("lido", ""))[:20]:  # atualizar stock e preço dos mais antigos
        try:
            n = dados_produto(d["url"])
            for k in ("preco", "stock", "imagem", "imagens", "nome"):
                if n.get(k): d[k] = n[k]
            d["lido"] = agora
        except Exception as e: print("Anime: falhou", d["url"], e)
    cat = sorted(por_url.values(), key=lambda d: d.get("data", ""), reverse=True)
    json.dump(cat, open(f, "w"), ensure_ascii=False, indent=0)
    raiz = os.path.dirname(aqui)
    json.dump(cat, open(os.path.join(raiz, "anime.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    if falta: print(f"Anime: {min(len(falta), 40)} produtos juntados ({len(falta)} em falta).")


GUNDAM_RX = (r"gundam|gunpla|^model-kit-(?:hg[a-z]*|mg[a-z]*|rg|pg|eg|entry-grade|sd|re-100|full-mechanics|1-144|1-100|1-60)-"
             r"|^bandai-spirits-(?:entry|model|.*nipper|.*sanding|.*tool)|action-base")
GUNDAM_FORA = r"ryuoumaru|hueckebein|digimon|one-piece|magic-the-gathering"


def catalogo_gundam(atuais):
    """Tudo o que é Gundam na loja (Gunpla, Gundam Card Game, Gundam Assemble, ferramentas, figuras) para
    gundam.weatherlightgames.pt. Guarda bot/gundam_produtos.json: até 40 produtos novos por passagem e
    volta a ler o stock de 20 dos mais antigos."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    f = os.path.join(aqui, "gundam_produtos.json")
    try: cat = json.load(open(f))
    except (FileNotFoundError, ValueError): cat = []
    sim, fora = re.compile(GUNDAM_RX, re.I), re.compile(GUNDAM_FORA, re.I)
    quer = lambda u: bool(sim.search(u.rsplit("/", 1)[-1])) and not fora.search(u.rsplit("/", 1)[-1])
    por_url = {d["url"]: d for d in cat if d["url"] in atuais and quer(d["url"])}
    falta = sorted(u for u in atuais if u not in por_url and quer(u))
    agora = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    for u in falta[:40]:
        try:
            d = dados_produto(u)
            if not d.get("nome"): continue
            d["data"] = d["lido"] = agora
            por_url[u] = d
        except Exception as e: print("Gundam: falhou", u, e)
    for d in sorted(por_url.values(), key=lambda d: d.get("lido", ""))[:20]:
        try:
            n = dados_produto(d["url"])
            for k in ("preco", "stock", "imagem", "imagens", "nome"):
                if n.get(k): d[k] = n[k]
            d["lido"] = agora
        except Exception as e: print("Gundam: falhou", d["url"], e)
    cat = sorted(por_url.values(), key=lambda d: d.get("data", ""), reverse=True)
    json.dump(cat, open(f, "w"), ensure_ascii=False, indent=0)
    if falta: print(f"Gundam: {min(len(falta), 40)} produtos juntados ({len(falta)} em falta).")


def atualizar(padrao):
    """Volta a ler preço, stock, nome e imagens dos produtos cujo endereço corresponde ao padrão (expressão regular),
    em todos os sítios onde estão guardados: novidades (dados.json), sets, anime e Gundam."""
    rx = re.compile(padrao, re.I)
    aqui = os.path.dirname(os.path.abspath(__file__))
    ficheiros = [os.path.join(os.path.dirname(aqui), "dados.json")] + [os.path.join(aqui, f) for f in ("sets_produtos.json", "anime_produtos.json", "gundam_produtos.json")]
    listas = {}
    for f in ficheiros:
        try: listas[f] = json.load(open(f))
        except (FileNotFoundError, ValueError): pass
    urls = sorted({d["url"] for l in listas.values() for d in l if rx.search(d["url"].rsplit("/", 1)[-1])})
    novos = {}
    for u in urls:
        try: novos[u] = dados_produto(u)
        except Exception as e: print("Atualizar: falhou", u, e)
    for f, l in listas.items():
        n = 0
        for d in l:
            x = novos.get(d["url"])
            if not x: continue
            for k in ("preco", "stock", "imagem", "imagens", "nome"):
                if x.get(k) not in (None, "", []): d[k] = x[k]
            d["lido"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()); n += 1
        if n: json.dump(l, open(f, "w"), ensure_ascii=False, indent=0 if f.endswith("produtos.json") else 1)
    for u, x in novos.items(): print("Atualizado:", u.rsplit("/", 1)[-1], "→", x.get("preco"), x.get("stock"))
    print(f"Atualizar: {len(novos)} de {len(urls)} produtos lidos.")


PRENDAS_RX = (r"card-game|tcg|pokemon|magic-the-gathering|yu-gi-oh|riftbound|lorcana|digimon|star-wars-unlimited|cyberpunk|weiss|union-arena"
              r"|dungeons|d-d-|dnd|ttrpg|dice|dados|daggerheart|pathfinder|cthulhu|rpg|game-master|gm-screen"
              r"|sleeve|deck-box|deck-case|playmat|binder|portfolio|album|toploader|card-case|game-shell|zipfolio|flexifolio|sidekick|bastion|squire|game-castle|dungeon")
PRENDAS_FORA = r"model-kit|figura|figure|plush|peluche|funko|blind|gundam-assemble"


def catalogo_prendas(atuais):
    """Cartas colecionáveis, TTRPGs e acessórios da loja, para o Guia de Prendas (bot/prendas_produtos.json).
    Junta até 40 produtos novos por passagem (no máximo 4 minutos, porque a loja responde 429 a pedidos seguidos)
    e volta a ler o stock e o preço de 15 dos mais antigos."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    f = os.path.join(aqui, "prendas_produtos.json")
    try: cat = json.load(open(f))
    except (FileNotFoundError, ValueError): cat = []
    sim, fora = re.compile(PRENDAS_RX, re.I), re.compile(PRENDAS_FORA, re.I)
    quer = lambda u: bool(sim.search(u.rsplit("/", 1)[-1])) and not fora.search(u.rsplit("/", 1)[-1])
    por_url = {d["url"]: d for d in cat if d["url"] in atuais and quer(d["url"])}
    prio = ["pokemon", "magic-the-gathering", "one-piece", "riftbound", "dungeons", "dice", "yu-gi-oh", "gundam-card-game"]
    ordem = lambda u: (next((i for i, x in enumerate(prio) if x in u), len(prio)), u)
    falta = sorted((u for u in atuais if u not in por_url and quer(u)), key=ordem)  # os jogos mais procurados primeiro
    agora = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    t0 = time.time()
    for u in falta[:40]:
        if time.time() - t0 > 240: break
        try:
            d = dados_produto(u)
            if not d.get("nome"): continue
            d["data"] = d["lido"] = agora
            por_url[u] = d
        except Exception as e: print("Prendas: falhou", u, e)
    for d in sorted(por_url.values(), key=lambda d: d.get("lido", ""))[:15]:
        if time.time() - t0 > 300: break
        try:
            n = dados_produto(d["url"])
            for k in ("preco", "stock", "imagem", "imagens", "nome"):
                if n.get(k): d[k] = n[k]
            d["lido"] = agora
        except Exception as e: print("Prendas: falhou", d["url"], e)
    json.dump(sorted(por_url.values(), key=lambda d: d.get("data", ""), reverse=True), open(f, "w"), ensure_ascii=False, indent=0)
    if falta: print(f"Prendas: {len(falta)} em falta antes desta passagem.")


def main():
    estado_f = sys.argv[1]
    webhook = os.environ.get("DISCORD_WEBHOOK", "").strip()
    if "--atualizar" in sys.argv:
        atualizar(sys.argv[sys.argv.index("--atualizar") + 1]); pagina.gerar(); return
    for modo in ("--teste", "--adicionar"):  # produtos indicados à mão
        if modo in sys.argv:
            urls = [u.split("?")[0].rstrip("/") for u in sys.argv[sys.argv.index(modo) + 1:]]
            ds = [dados_produto(u) for u in urls]
            print(json.dumps([embed(d) for d in ds], ensure_ascii=False, indent=1))
            if modo == "--teste" and webhook: publicar(webhook, ds)
            print(f"Página: {pagina.acrescentar(ds)} produtos juntados."); pagina.gerar()
            return
    atuais = produtos_do_sitemap()
    if len(atuais) < 50:
        sys.exit(f"Sitemap com só {len(atuais)} produtos: algo correu mal, não faço nada.")
    if not os.path.exists(estado_f):
        json.dump(sorted(atuais), open(estado_f, "w"), indent=0)
        print(f"Primeira execução: {len(atuais)} produtos registados, nada publicado.")
        return
    vistos = set(json.load(open(estado_f)))
    novos = sorted(atuais - vistos)
    print(f"{len(atuais)} produtos no site, {len(novos)} novos.")
    sem_discord = os.environ.get("SEM_DISCORD", "").lower() in ("1", "true", "sim")
    try: catalogo_sets(atuais - set(novos))
    except Exception as e: print("Sets: falhou", e)
    try: catalogo_anime(atuais)
    except Exception as e: print("Anime: falhou", e)
    try: catalogo_gundam(atuais)
    except Exception as e: print("Gundam: erro no catálogo", e)
    try: catalogo_prendas(atuais)
    except Exception as e: print("Prendas: erro no catálogo", e)
    if novos:
        if not webhook and not sem_discord: sys.exit("Falta o segredo DISCORD_WEBHOOK.")
        ds = []
        for u in novos[:30]:  # proteção: no máximo 30 por hora
            try: ds.append(dados_produto(u))
            except Exception as e: print("Falhou", u, e)
        if sem_discord: print("Sem Discord: só junto ao site.")
        else: publicar(webhook, ds)
        pagina.acrescentar(ds); pagina.gerar()
        vistos |= set(novos)
        json.dump(sorted(vistos), open(estado_f, "w"), indent=0)


if __name__ == "__main__":
    main()
