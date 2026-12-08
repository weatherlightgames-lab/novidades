#!/usr/bin/env python3
"""Gera o site anime.weatherlightgames.pt (repositório weatherlightgames-lab/anime).

Usa o catálogo que o bot das novidades junta (bot/anime_produtos.json + bot/anime.json) e o aspeto
das novidades (pagina.py). Corre no GitHub Actions do repositório anime:
    python3 _nov/bot/anime_site.py --saida .
A configuração própria do site (imagens dos animes e a equipa) está em <saida>/config.json.
"""
import argparse, datetime as dt, hashlib, html, json, os, re, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pagina as P  # noqa: E402

BASE = "https://anime.weatherlightgames.pt"
NOV = "https://novidades.weatherlightgames.pt"
UTM = "utm_source=anime&utm_medium=site&utm_campaign=anime"
CATS = ["Figuras", "Blind Boxes", "Peluches", "Model Kits", "Acessórios", "Outros"]
SETS_POR_JOGO = {"one-piece": "One Piece Card Game", "pokemon": "Pokémon TCG", "digimon": "Digimon Card Game", "gundam": "Gundam Card Game"}
MARCA_TCG = {"one-piece": "one-piece-card-game", "pokemon": "pokemon-tcg", "digimon": "digimon-card-game", "gundam": "gundam-card-game"}
NOME_JOGO = {"one-piece": "One Piece Card Game", "pokemon": "Pokémon TCG", "digimon": "Digimon Card Game", "gundam": "Gundam Card Game"}


# Perguntas sobre figuras (mesmas respostas do guia das Novidades e da Central de Ajuda)
DUVIDAS = [
    ("As figuras são oficiais?", "Sim. Todas as figuras da Weatherlight são produtos oficiais, licenciados e de fabricantes autorizados."),
    ("Qual é a diferença entre uma Prize Figure e uma Scale Figure?",
     "As Prize Figures foram criadas como prémio nas máquinas japonesas e têm ótima relação entre qualidade e preço, ideais para começar uma coleção. "
     "As Scale Figures seguem uma escala definida (1/7, 1/8…), com mais detalhe e acabamentos mais elaborados."),
    ("As figuras vêm montadas?", "A maioria chega praticamente pronta a expor. Às vezes basta encaixar a base ou pequenas peças, sem ferramentas nem cola."),
    ("Como funcionam as Blind Boxes?",
     "É uma caixa fechada: só descobres que figura te saiu depois de a abrir, e podem sair repetidas. Algumas coleções têm uma figura Secret, mais rara. "
     "Vendemos as Blind Boxes seladas e não as abrimos, pesamos ou tentamos identificar antes da venda: a surpresa é igual para todos."),
    ("Como devo limpar e conservar uma figura?",
     "O ideal é remover o pó regularmente com um pano macio ou um pincel de cerdas suaves e evitar a exposição prolongada à luz solar direta ou a ambientes com muita humidade."),
    ("Posso pedir ajuda para escolher uma figura?",
     "Claro! Quer estejas à procura da tua primeira figura ou de uma peça específica, podemos aconselhar-te de acordo com o teu orçamento, a tua série favorita ou o tipo de figura que procuras."),
    ("Fazem pré-encomendas de figuras?", "Não fazemos pré-encomendas de figuras, mas se procuras uma em específico fala connosco: vemos se é possível encomendá-la."),
]


def duvidas_html():
    return (f'<section class="box faq"><h2>Dúvidas sobre figuras e Blind Boxes?</h2>{P.faq(DUVIDAS)}'
            f'<p class="lks2"><a class="insc" href="{NOV}/guia/#figuras"{P.NOVA}>📖 Guia: o que estou a comprar?</a>'
            f'<a class="insc" href="{P.CA}"{P.NOVA}>❓ Central de Ajuda</a><a class="insc" href="{P.GL}"{P.NOVA}>🔤 Glossário</a></p></section>')


def duvidas_ld(url):
    return {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in DUVIDAS]}


def cor(fid):
    """Cor estável por anime (para os cartões sem imagem)."""
    h = int(hashlib.md5(fid.encode()).hexdigest()[:6], 16)
    return f"hsl({h % 360} 38% 32%)"


def carregar(saida):
    cfg = json.load(open(os.path.join(AQUI, "anime.json")))
    try: prod = json.load(open(os.path.join(AQUI, "anime_produtos.json")))
    except (FileNotFoundError, ValueError): prod = []
    try: site = json.load(open(os.path.join(saida, "config.json")))
    except (FileNotFoundError, ValueError): site = {}
    for d in prod:
        d["tipo"] = "Blind Boxes" if re.search(r"blind ?bag|re-?ment|surprise|chara catcher", d.get("nome") or "", re.I) else P.tipo(d.get("nome"))
        if d["tipo"] in ("TCG", "TTRPGs", "Bilhetes", "Miniaturas"): d["tipo"] = "Outros"
    disp = [d for d in prod if d.get("stock", "InStock") in ("InStock", "LimitedAvailability", "PreOrder", "BackOrder", "")]
    return cfg, disp, site


def card(d):
    fs = P.fotos(d); alt = html.escape(d["nome"]); u = html.escape(P.loja_url(d["url"], UTM))
    img = "".join(f'<img src="{html.escape(P.quadrado(x))}" alt="{alt if i == 0 else ""}" loading="lazy"{" class=on" if i == 0 else ""}>'
                  for i, x in enumerate(fs)) or '<i></i>'
    if len(fs) > 1: img += '<b class="dots">' + "<u></u>" * len(fs) + "</b>"
    c = P.ESTILO_TIPO.get(d["tipo"], ("", "var(--muted)"))[1]
    pre = '<span class="pre">Pré-venda</span>' if d.get("stock") == "PreOrder" else ""
    return (f'<article class="np" data-t="{html.escape(d["tipo"])}">'
            f'<a class="phl" href="{u}"{P.NOVA} tabindex="-1" aria-hidden="true"><span class="ph{" sl" if len(fs) > 1 else ""}">{img}</span></a>'
            f'<span class="tg"><span class="chip" style="color:{c}">{html.escape(d["tipo"])}</span>{pre}</span>'
            f'<a class="nm" href="{u}"{P.NOVA}><strong>{alt}</strong></a><span class="price">{P.preco(d.get("preco"))}</span></article>')


def filtros(lista):
    presentes = [t for t in CATS if any(d["tipo"] == t for d in lista)]
    if len(presentes) < 2: return ""
    return ('<div class="flt"><p class="flt-t">Filtra por categoria <span>· podes escolher várias</span></p>'
            '<div class="filters" role="group" aria-label="Filtra por categoria">'
            '<button type="button" class="f f-all" data-t="all" aria-pressed="true"><img src="/logos/wl.webp" alt="" width="139" height="160">Todas</button>'
            + "".join(f'<button type="button" class="f" data-t="{html.escape(t)}" aria-pressed="false" style="--gc:{P.ESTILO_TIPO.get(t, ("", "#46677a"))[1]}">'
                      f'<span class="ic" aria-hidden="true">{P.ESTILO_TIPO.get(t, ("✨",))[0]}</span>{html.escape(t)}</button>' for t in presentes)
            + '</div></div>')


# ---- Gundam: página que junta tudo o que há de Gundam em Évora ----
GRAUS = [
    ("Entry Grade", r"\bentry grade\b|\beg\b", "1/144 · Ideal para começar: monta-se à mão, sem cola nem tinta."),
    ("High Grade (HG)", r"\bhg[a-z]*\b", "1/144 · O mais popular: equilibra simplicidade e detalhe, com muita variedade de modelos."),
    ("Real Grade (RG)", r"\brg\b", "1/144 · Mais detalhe no mesmo tamanho do HG, e mais exigente de montar."),
    ("Master Grade (MG)", r"\bmg[a-z]*\b", "1/100 · Modelos maiores e mais complexos, com estrutura interna."),
    ("Perfect Grade (PG)", r"\bpg\b", "1/60 · O topo da Bandai: enormes e cheios de detalhe."),
    ("SD Gundam", r"\bsd\b|sdcs|sdex", "Versões pequenas e “cabeçudas”, rápidas e divertidas de montar."),
]
GUNDAM_FAQ = [
    ("O que é Gunpla?", "São os Model Kits de Gundam (Gundam + Plastic Model), da Bandai. Na Weatherlight, em Évora, tens Entry Grade, High Grade, Real Grade e Master Grade."),
    ("Qual é o melhor Gunpla para começar?", "Um Entry Grade (EG) ou um High Grade (HG). Têm instruções claras e montagem simples; alguns fazem-se em cerca de uma hora."),
    ("Preciso de cola ou tinta para montar um Gunpla?", "Não. As peças encaixam por pressão (Snap-Fit). Para começar basta um alicate de corte (Nipper) e uma lima ou esponja abrasiva para as pequenas marcas."),
    ("Onde posso jogar Gundam Card Game e Gundam Assemble em Évora?", "Na Weatherlight, em Évora, com eventos regulares e eventos especiais. As datas estão no nosso calendário de eventos."),
]


def grau(nome):
    n = (nome or "").lower()
    return next((g for g, rx, _ in GRAUS if re.search(rx, n)), "Outros Model Kits")


def gundam_corpo(lista):
    kits = [d for d in lista if d["tipo"] == "Model Kits"]
    resto = [d for d in lista if d["tipo"] != "Model Kits"]
    grupos = ""
    for g, _, txt in GRAUS + [("Outros Model Kits", "", "Kits especiais, acessórios e outras escalas.")]:
        gl = [d for d in kits if grau(d["nome"]) == g]
        if gl:
            grupos += (f'<section class="dia sec"><h3 class="gr">{g} <small>{len(gl)}</small></h3><p class="m gr-t">{txt}</p>'
                       f'<div class="grid">{"".join(card(d) for d in gl)}</div></section>')
    if resto:
        grupos += f'<section class="dia sec"><h3 class="gr">Figuras e outros produtos</h3><div class="grid">{"".join(card(d) for d in resto)}</div></section>'
    ev = "https://eventos.weatherlightgames.pt"
    loja = lambda c: P.loja_url(f"{P.LOJA}/category/{c}", UTM)
    indice = ('<nav class="gnav"><a href="#gunpla">🤖 Gunpla</a><a href="#cartas">🃏 Gundam Card Game</a>'
              '<a href="#assemble">⚔️ Gundam Assemble</a><a href="#perguntas">❓ Perguntas</a></nav>')
    gunpla = (f'<h2 id="gunpla" class="gh">Gunpla em Évora</h2>'
              f'<p class="m">Os Model Kits de Gundam disponíveis agora na Weatherlight, organizados por grau. '
              f'Não sabes por onde começar? Vê o <a href="{NOV}/guia/#modelkits"{P.NOVA}>guia de Model Kits</a> ou fala connosco na loja.</p>'
              f'{filtros(lista)}{grupos}')
    cartas = (f'<section class="box sabias" id="cartas"><h2>Gundam Card Game em Évora</h2>'
              f'<p class="m">O jogo de cartas colecionáveis de Gundam joga-se todas as semanas na Weatherlight, com eventos regulares, Release Events '
              f'e eventos para quem está a começar. O set mais recente é o <a href="{NOV}/sets/gd06/"{P.NOVA}>GD06 Stardust Trails</a>.</p>'
              f'<p class="lks2"><a class="insc" href="{ev}/gundam/"{P.NOVA}>📅 Eventos de Gundam Card Game</a>'
              f'<a class="insc" href="{NOV}/sets/gd06/"{P.NOVA}>🆕 GD06 Stardust Trails</a>'
              f'<a class="insc" href="{loja("gundam-card-game-booster-displays")}"{P.NOVA}>🛒 Cartas na loja</a></p></section>')
    assemble = (f'<section class="box sabias" id="assemble"><h2>Gundam Assemble em Évora</h2>'
                f'<p class="m">O jogo de miniaturas de Gundam da Bandai, mais pequeno e rápido do que os outros jogos de miniaturas. '
                f'Cada jogador monta um Squad de 3 Mobile Suits e 9 Tactics Cards. Na Weatherlight há Demo Events para aprender a jogar e Friendly Battles.</p>'
                f'<p class="lks2"><a class="insc" href="{ev}/gundam-assemble/"{P.NOVA}>📅 Eventos de Gundam Assemble</a>'
                f'<a class="insc" href="{loja("gundam-assemble")}"{P.NOVA}>🛒 Gundam Assemble na loja</a></p></section>')
    faq = f'<section class="box faq" id="perguntas"><h2>Perguntas frequentes sobre Gundam</h2>{P.faq(GUNDAM_FAQ)}</section>'
    return f'{indice}\n{gunpla}\n{cartas}\n{assemble}\n{faq}'


# ---- Pedido de figura (por e-mail) ----
def pedido_html(lingua="pt", anime=None):
    from urllib.parse import quote
    e = P.loja_ld().get("email", "")
    if not e: return ""
    if lingua == "en":
        assunto, corpo = "Figure request", f"Hi! I'm looking for:\n\nAnime: {anime or ''}\nCharacter / product:\nName:\n"
        return (f'<section class="box sabias pedido"><h2>Looking for a figure we don\'t have?</h2>'
                f'<p class="m">Tell us which one: we\'ll check whether we can order it for you.</p>'
                f'<p class="lks2"><a class="insc" href="mailto:{e}?subject={quote(assunto)}&amp;body={quote(corpo)}">✉️ Request a figure</a></p></section>')
    assunto, corpo = "Pedido de figura", f"Olá! Procuro:\n\nAnime: {anime or ''}\nPersonagem / produto:\nNome:\n"
    return (f'<section class="box sabias pedido"><h2>Procuras uma figura que não temos?</h2>'
            f'<p class="m">Diz-nos qual é: vemos se a conseguimos encomendar para ti. Não fazemos pré-encomendas, mas tentamos sempre ajudar.</p>'
            f'<p class="lks2"><a class="insc" href="mailto:{e}?subject={quote(assunto)}&amp;body={quote(corpo)}">✉️ Pedir uma figura</a></p></section>')


def misturar(lista):
    """Ordena alternando os animes (para uma lista variada em vez de 10 produtos seguidos do mesmo)."""
    grupos = {}
    for d in sorted(lista, key=lambda d: d.get("data", ""), reverse=True): grupos.setdefault(d.get("franquia"), []).append(d)
    out, filas = [], sorted(grupos.values(), key=len, reverse=True)
    while any(filas):
        for f in filas:
            if f: out.append(f.pop(0))
    return out


# ---- Prendas de Natal (por preço) ----
FAIXAS = [("ate-15", "Até 15 €", 0, 15), ("ate-30", "Até 30 €", 15, 30), ("ate-50", "Até 50 €", 30, 50), ("colecionadores", "Para colecionadores", 50, 10**6)]
PRENDAS_FAQ = [
    ("Qual é a melhor prenda para um fã de anime?", "Uma figura ou um peluche da personagem favorita é sempre uma aposta segura. As Prize Figures têm ótima relação entre qualidade e preço; as Scale Figures são para quem já coleciona."),
    ("E se não souber qual é o anime favorito?", "As Blind Boxes são uma boa escolha: são uma surpresa para quem as abre. Também podes passar pela loja em Évora e ajudamos-te a escolher."),
    ("Posso comprar online e levantar na loja?", "Sim. Na loja online podes escolher envio para todo o país ou levantamento na loja, em Évora."),
]


def prendas_html(disp):
    seccoes, nav = "", []
    for slug, nome, mn, mx in FAIXAS:
        gl = misturar([d for d in disp if isinstance(d.get("preco"), (int, float)) and mn < d["preco"] <= mx])[:24]
        if not gl: continue
        nav.append(f'<a href="#{slug}">{nome}</a>')
        seccoes += (f'<section class="dia sec" id="{slug}"><h2>{nome}</h2>'
                    f'<div class="grid">{"".join(card(d) for d in gl)}</div></section>')
    return seccoes, nav


def cartao_anime(f, n, site, href=True, rodape=None):
    im = site.get("imagens", {}).get(f["id"], {})
    fundo = (f'background-image:url({im["src"]});background-position:{im.get("foco", "50% 30%")}' if im.get("src")
             else f'background:linear-gradient(135deg,{cor(f["id"])},#13232a)')
    sem = "" if im.get("src") else f'<b>{html.escape(f["nome"])}</b>'
    info = rodape if rodape is not None else (f'{n} produto{"s" if n != 1 else ""} na loja' if n else "Brevemente na loja")
    tag = "a" if href else "div"
    attr = (' href="https://gundam.weatherlightgames.pt/"' if f["id"] == "gundam" else f' href="/{f["id"]}/"') if href else ""
    return (f'<{tag} class="anc" data-n="{n}"{attr}><span class="anc-im{" sem" if sem else ""}" style="{fundo}">{sem}</span>'
            f'<span class="anc-t"><strong>{html.escape(f["nome"])}</strong><small>{info}</small></span></{tag}>')


CSS = (".animes{display:grid;grid-template-columns:repeat(auto-fill,minmax(9.5rem,1fr));gap:.6rem}"
       ".anc{display:grid;background:var(--paper);border:1px solid var(--line);border-radius:8px;overflow:hidden;text-decoration:none;color:inherit}"
       "a.anc:hover{border-color:var(--sea-2)}"
       ".anc-im{height:3.6rem;background-size:cover;background-repeat:no-repeat;display:grid;place-items:center}"
       ".anc-im.sem b{color:#eef3f3;font-weight:400;font-size:.68rem;letter-spacing:.05em;text-transform:uppercase;text-align:center;padding:0 1rem;line-height:1.25}"
       ".anc-t{padding:.5rem .7rem;display:grid;gap:.1rem}.anc-t small{color:var(--muted);font-size:.75rem}.animes .anc-t{padding:.45rem .65rem}.animes .anc-t strong{font-weight:400;font-size:.82rem;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.animes .anc-t small{font-size:.7rem}"
       ".equipa{display:grid;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));gap:.6rem}"
       ".equipa .anc-t strong{font-weight:400;font-size:.88rem;line-height:1.3}.pre{font-size:.72rem;color:var(--brass);margin-left:.4rem}"
       ".sabias{border-left:3px solid var(--brass)}.sabias h2{margin-bottom:.4rem}"
       ".sec{margin:0 0 2rem}"
       ".animes .mais,.animes .vm{display:none}.animes.aberto .mais,.animes.aberto .vm{display:grid}.animes.aberto .vt{display:none}"
       ".vt-im{position:relative;display:grid;place-items:stretch;grid-template-columns:repeat(3,1fr);grid-auto-rows:1fr;gap:1px;background:#13232a;padding:0}"
       ".vt-im i{display:block;background-size:cover;background-repeat:no-repeat;opacity:.85}"
       ".vt-im b{position:absolute;inset:0;display:grid;place-items:center;color:#fff;font-weight:400;font-size:1.15rem;background:rgba(19,35,42,.45)}"
       ".vm{font:inherit;text-align:left;cursor:pointer;padding:0}.vm:hover{border-color:var(--sea-2)}.vm-im{background:var(--foam);display:grid;place-items:center}.vm-im b{font-weight:400;font-size:1.2rem;color:var(--sea-2)}"
       ".vt{font:inherit;text-align:left;cursor:pointer;padding:0}.vt:hover{border-color:var(--sea-2)}"
       ""
       ".eq-im{display:grid;height:5rem}.eq-p,.eq-a{background-size:cover;background-repeat:no-repeat;background-position:50% 30%}"
       ".eq-a.sem{display:grid;place-items:center}.eq-a.sem b{color:#eef3f3;font-weight:500;font-size:.85rem;text-transform:uppercase;text-align:center;padding:0 .6rem}"
       ".eq .anc-t small{font-size:.75rem}"
       ".gnav{display:flex;flex-wrap:wrap;gap:.4rem;margin:0 0 1.6rem}.gnav a{border:1px solid var(--line);background:var(--paper);border-radius:999px;padding:.35rem .8rem;text-decoration:none;color:inherit;font-size:.85rem}.gnav a:hover{border-color:var(--sea-2)}"
       ".gh{margin:0 0 .4rem}.gr{font-weight:500;font-size:1.05rem;margin:0 0 .15rem}.gr small{color:var(--muted);font-weight:400;font-size:.8rem;margin-left:.3rem}.gr-t{margin:0 0 .7rem;font-size:.85rem}"
       ".natal{display:grid;grid-template-columns:9rem 1fr;align-items:center;background:var(--paper);border:1px solid var(--line);border-left:3px solid #b23a2e;border-radius:8px;overflow:hidden;text-decoration:none;color:inherit;margin:0 0 2rem}.natal:hover{border-color:#b23a2e}"
       ".natal-im{height:4.6rem;background:url(/img/prendas.webp) 50% 55%/cover no-repeat}.natal-t{padding:.6rem 1rem;display:grid;gap:.15rem}.natal-t strong{font-weight:500}.natal-t small{color:var(--muted);font-size:.8rem}"
       ".pedido{border-left-color:var(--sea-2)}.faixa{margin-bottom:1.75rem}")


def casca(titulo, desc, url, cab, corpo, ld, og="", js="", lingua="pt", alt=None):
    t = P.casca(titulo, desc, url, cab, corpo, ld, og, js, lingua=lingua, alt=alt)
    t = t.replace('href="/primeira-compra/"', f'href="{NOV}/primeira-compra/"')
    t = re.sub(r'<link rel="alternate" type="application/rss\+xml"[^>]*>\n', "", t)
    t = t.replace('content="Novidades WL"', 'content="Anime WL"')
    return t.replace("</style>", CSS + "</style>", 1)


def cab(titulo, sub, crumbs, banner=None, foco="50% 30%"):
    if banner: return P.cab_faixa(titulo, sub, crumbs, banner, foco)
    return (f'<header>\n  <div class="wrap">\n    <span class="crumbs">{crumbs}</span>\n'
            f'    <h1>{titulo}</h1>\n    <p class="sub">{sub}</p>\n  </div>\n</header>')


def cab_home(ld_loja):
    end = ld_loja.get("address", {}); loja = P.loja_url(P.LOJA + "/", UTM)
    return (f'<header class="home">\n  <div class="wrap">\n    <span class="eyebrow">Só o que está disponível · Évora</span>\n'
            f'    <h1>Anime <em>em Évora</em></h1>\n'
            f'    <p class="sub">O universo do anime na Weatherlight, a tua loja de hobby em Évora, no Alentejo</p>\n'
            f'    <p class="lede">Figuras, Blind Boxes, Peluches e Model Kits dos teus animes favoritos. Mostramos aqui só o que está disponível agora, '
            f'e a lista atualiza-se sozinha sempre que chega algo novo. Encontras na nossa <a href="{loja}"{P.NOVA}>loja online</a> e na loja física em Évora.</p>\n'
            f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span><span>{P.TELEFONE}</span>'
            f'<a href="{loja}"{P.NOVA}>Loja online</a><a href="{P.INSTAGRAM}"{P.NOVA}>Instagram</a><a href="{P.TIKTOK}"{P.NOVA}>TikTok</a>'
            f'<a href="{NOV}/"{P.NOVA}>🆕 Novidades</a><a href="https://eventos.weatherlightgames.pt/"{P.NOVA}>📅 Eventos</a>'
            f'<a href="{NOV}/vens-de-fora/"{P.NOVA}>📍 Vens de fora de Évora?</a><a href="/prendas/">🎄 Prendas</a><a href="/en/" hreflang="en" lang="en">🇬🇧 English</a></div>\n  </div>\n</header>')


def escrever(saida, rel, txt):
    f = os.path.join(saida, rel); os.makedirs(os.path.dirname(f) or saida, exist_ok=True); open(f, "w").write(txt)


def gerar(saida):
    cfg, disp, site = carregar(saida)
    fr = {f["id"]: f for f in cfg["franquias"]}
    por = {}
    for d in disp:
        if d.get("franquia") in fr: por.setdefault(d["franquia"], []).append(d)
    # Ordem da grelha: conta só o que não é Model Kit (senão os Gunpla põem o Gundam sempre à frente)
    ativos = sorted(por, key=lambda k: (-sum(d["tipo"] in ("Figuras", "Blind Boxes", "Peluches") or (d["tipo"] == "Outros" and k != "gundam") for d in por[k]), -len(por[k]), fr[k]["nome"]))
    ld_loja = P.loja_ld(); ld_loja["@id"] = P.LOJA + "/#loja"
    hoje = dt.date.today().isoformat()
    urls = [BASE + "/"]
    js = P.JS_FOTOS + P.JS_FILTROS

    # ---- páginas de cada anime ----
    for k in ativos:
        f, lista = fr[k], por[k]
        url = f"{BASE}/{k}/"
        if k == "gundam":  # o Gundam tem site próprio: esta página só reencaminha
            escrever(saida, "gundam/index.html", '<!doctype html><html lang="pt"><head><meta charset="utf-8"><title>Gundam em Évora</title>'
                     '<meta name="robots" content="noindex"><link rel="canonical" href="https://gundam.weatherlightgames.pt/">'
                     '<meta http-equiv="refresh" content="0; url=https://gundam.weatherlightgames.pt/"></head>'
                     '<body><p><a href="https://gundam.weatherlightgames.pt/">Gundam em Évora</a></p></body></html>')
            continue
        im = site.get("imagens", {}).get(k, {})
        h1 = f"{html.escape(f['nome'])} <em>em Évora</em>"
        tipos = [t for t in CATS if any(d["tipo"] == t for d in lista)]
        tipos_txt = (", ".join(tipos[:-1]) + " e " + tipos[-1]) if len(tipos) > 1 else (tipos[0] if tipos else "Produtos")
        sub = f"{tipos_txt} de {html.escape(f['nome'])}, na Weatherlight, em Évora"
        sabias = ""
        if f.get("tcg"):
            jn = NOME_JOGO.get(k, f["nome"] + " Card Game")
            atual = sorted((x for x in P.SETS if x["jogo"] == SETS_POR_JOGO.get(k) and not P.set_futuro(x) and not P.set_anterior(x)),
                           key=lambda x: x.get("lancamento", ""))
            atual = atual[-1] if atual else None
            marca = MARCA_TCG.get(k)
            txt_set = (f' O set mais recente é o <a href="{NOV}/sets/{atual["slug"]}/"{P.NOVA}>{html.escape(P.set_nome(atual))}</a>.' if atual else "")
            sabias = (f'<section class="box sabias"><h2>Sabias que há um jogo de cartas colecionáveis de {html.escape(f["nome"])}?</h2>'
                      f'<p class="m">Chama-se {html.escape(jn)} e joga-se todas as semanas na Weatherlight, em Évora, com eventos para quem está a começar.{txt_set}</p>'
                      f'<p class="lks2"><a class="insc" href="https://eventos.weatherlightgames.pt/{f["tcg"]}/"{P.NOVA}>📅 Eventos de {html.escape(jn)}</a>'
                      + (f'<a class="insc" href="{NOV}/sets/{atual["slug"]}/"{P.NOVA}>🆕 {html.escape(P.set_nome(atual))}</a>' if atual else "")
                      + (f'<a class="insc" href="{P.loja_url(P.LOJA + "/brand/" + marca, UTM)}"{P.NOVA}>🛒 {html.escape(jn)} na loja</a>' if marca else "")
                      + f'<a class="insc" href="{NOV}/tcg/"{P.NOVA}>🃏 Últimos lançamentos</a></p></section>')
        perguntas = [
            (f"Onde posso comprar produtos de {html.escape(f['nome'])} em Évora?",
             f"Na Weatherlight Games &amp; Collectibles, em Évora: na loja física ou na nossa <a href=\"{P.loja_url(P.LOJA + '/', UTM)}\"{P.NOVA}>loja online</a>, com envio para todo o país ou levantamento na loja."),
        ]
        if k == "gundam":
            perguntas = perguntas + GUNDAM_FAQ
            corpo = (f'{gundam_corpo(lista)}\n{pedido_html(anime="Gundam")}\n<section class="box faq"><h2>Onde comprar</h2>{P.faq(perguntas[:1])}</section>\n'
                     f'<p class="ver"><a class="insc" href="/">← Todos os animes</a></p>')
        else: corpo = ((sabias + "\n" if k == "pokemon" else "") + f'{filtros(lista)}\n<section class="sec"><div class="grid">{"".join(card(d) for d in lista)}</div></section>\n{"" if k == "pokemon" else sabias}\n'
                 f'{pedido_html(anime=f["nome"])}\n<section class="box faq"><h2>Perguntas frequentes</h2>{P.faq(perguntas)}</section>\n{duvidas_html()}\n'
                 f'<p class="ver"><a class="insc" href="/">← Todos os animes</a></p>')
        desc = (f"{tipos_txt} de {f['nome']} na Weatherlight, loja de anime e colecionáveis em Évora (Alentejo, Portugal): "
                f"{len(lista)} produto{'s' if len(lista) != 1 else ''} disponíve{'is' if len(lista) != 1 else 'l'} agora, na loja e online.")
        ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
            "@type": "CollectionPage", "name": f"{f['nome']} em Évora — Weatherlight", "url": url, "inLanguage": "pt-PT",
            "about": {"@id": ld_loja["@id"]}, "spatialCoverage": {"@type": "Place", "name": "Évora, Alentejo, Portugal"},
            "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": P.produto_ld(d, ld_loja)} for i, d in enumerate(lista)]}},
            {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": re.sub("<[^>]+>", "", p).replace("&amp;", "&"),
                                                             "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r).replace("&amp;", "&")}} for p, r in perguntas + ([] if k == "gundam" else DUVIDAS)]}]}
        og = (BASE + im["src"]) if im.get("src") else next((P.quadrado(P.fotos(d)[0]) for d in lista if P.fotos(d)), "")
        if k == "gundam":
            sub = "Gunpla, Gundam Card Game e Gundam Assemble na Weatherlight, em Évora"
            desc = (f"Tudo de Gundam em Évora: {len(lista)} produtos disponíveis (Gunpla HG, RG, MG, Entry Grade e mais), "
                    "Gundam Card Game e Gundam Assemble com eventos na Weatherlight, loja de hobby em Évora, no Alentejo.")
        titulo = "Gundam em Évora | Gunpla, Gundam Card Game e Gundam Assemble" if k == "gundam" else f"{f['nome']} em Évora | Anime na Weatherlight"
        escrever(saida, f"{k}/index.html", casca(titulo, desc, url,
                 cab(h1, sub, f'<a href="/">Anime em Évora</a> › {html.escape(f["nome"])}', im.get("src"), im.get("foco", "50% 30%")), corpo, ld, og, js))
        urls.append(url)

    # ---- página principal ----
    equipa = ""
    if site.get("equipa"):
        cs = []
        for p in site["equipa"]:
            f = fr.get(p["anime"]) or {"id": p["anime"], "nome": p.get("nome_anime", p["anime"])}
            im = site.get("imagens", {}).get(f["id"], {})
            anime_im = (f'<span class="eq-a" style="background-image:url({im["src"]});background-position:{im.get("foco", "50% 30%")}"></span>' if im.get("src")
                        else f'<span class="eq-a sem" style="background:linear-gradient(135deg,{cor(f["id"])},#13232a)"><b>{html.escape(f["nome"])}</b></span>')
            tag, attr = ("a", f' href="/{f["id"]}/"') if f["id"] in por else ("div", "")
            cs.append(f'<{tag} class="anc eq"{attr}><span class="eq-im">{anime_im}</span>'
                      f'<span class="anc-t"><small>{html.escape((p.get("artigo", "") + " " + p["pessoa"]).strip())} está a ver</small><strong>{html.escape(f["nome"])}</strong></span></{tag}>')
        equipa = f'<section class="sec"><h2>O que a equipa está a ver</h2><div class="equipa">{"".join(cs)}</div></section>'
    VISIVEIS = 14  # 3 linhas de 5 (com o "Ver todos")
    cartoes = [cartao_anime(fr[k], len(por[k]), site) for k in ativos]
    if len(cartoes) > VISIVEIS + 1:
        cartoes = cartoes[:VISIVEIS] + [c.replace('<a class="anc"', '<a class="anc mais"', 1) for c in cartoes[VISIVEIS:]]
        def ladrilho(k):
            im = site.get("imagens", {}).get(k, {})
            return (f'<i style="background-image:url({im["src"]});background-position:{im.get("foco", "50% 30%")}"></i>' if im.get("src")
                    else f'<i style="background:linear-gradient(135deg,{cor(k)},#13232a)"></i>')
        escondidos = ativos[VISIVEIS:]
        mosaico = "".join(ladrilho(k) for k in escondidos[:6])
        cartoes.insert(VISIVEIS, f'<button type="button" class="anc vt" aria-expanded="false" onclick="this.parentNode.classList.add(\'aberto\');this.setAttribute(\'aria-expanded\',\'true\')">'
                                 f'<span class="anc-im vt-im">{mosaico}<b>+{len(escondidos)}</b></span><span class="anc-t"><strong>Ver todos</strong>'
                                 f'<small>{len(ativos)} animes na loja</small></span></button>')
        cartoes.append('<button type="button" class="anc vm" onclick="const g=this.parentNode;g.classList.remove(\'aberto\');g.querySelector(\'.vt\').setAttribute(\'aria-expanded\',\'false\');g.scrollIntoView({block:\'nearest\'})">'
                       '<span class="anc-im vm-im"><b>↑</b></span><span class="anc-t"><strong>Ver menos</strong><small>Voltar aos principais</small></span></button>')
    grelha = "".join(cartoes)
    sem_gunpla = [d for d in disp if not (d.get("franquia") == "gundam" and d["tipo"] not in ("Figuras", "Blind Boxes", "Peluches"))]  # kits, tintas e ferramentas ficam na página de Gundam
    novos = sorted(sem_gunpla,
                   key=lambda d: d.get("data", ""), reverse=True)[:12]  # os Gunpla ficam na página de Gundam
    mes, dia = dt.date.today().month, dt.date.today().day
    natal = ('<a class="natal" href="/prendas/"><span class="natal-im"></span><span class="natal-t"><strong>🎄 Prendas de anime para o Natal</strong>'
             '<small>Ideias por preço: até 15 €, até 30 €, até 50 € e para colecionadores →</small></span></a>\n') if (mes == 12 and dia <= 25) or (mes == 11 and dia >= 15) else ""
    corpo = (f'{natal}{equipa}\n<section class="sec"><h2>Escolhe o teu anime</h2><div class="animes">{grelha}</div></section>\n'
             f'<section class="sec"><h2>Acabados de chegar</h2>{filtros(novos)}<div class="grid">{"".join(card(d) for d in novos)}</div>'
             f'<p class="m small">Vê tudo o que chega à loja nas <a href="{NOV}/"{P.NOVA}>Novidades Weatherlight</a>.</p></section>\n{pedido_html()}\n{duvidas_html()}')
    desc = ("Figuras, Blind Boxes e peluches de One Piece, Jujutsu Kaisen, Hatsune Miku e outros animes, na Weatherlight, "
            "loja de anime e colecionáveis em Évora (Alentejo, Portugal). Vê o que está disponível agora.")
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": "Anime em Évora — Weatherlight", "url": BASE + "/", "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
        "hasPart": [{"@type": "CollectionPage", "name": f"{fr[k]['nome']} em Évora", "url": f"{BASE}/{k}/"} for k in ativos]}, duvidas_ld(BASE + "/")]}
    escrever(saida, "index.html", casca("Anime em Évora | Figuras, Blind Boxes e peluches na Weatherlight", desc, BASE + "/",
             cab_home(ld_loja),
             corpo, ld, "", js, alt={"pt": BASE + "/", "en": BASE + "/en/"}))

    # ---- prendas de Natal ----
    url = BASE + "/prendas/"
    import prendas as PR
    lista_p = [d for d in sem_gunpla if d["tipo"] != "Acessórios"] + [d for d in disp if d.get("franquia") == "gundam" and d["tipo"] == "Model Kits" and (d.get("preco") or 0) <= 30][:4]
    lista_p = [d for d in misturar(lista_p) if isinstance(d.get("preco"), (int, float))]
    CATS_A = [("Figuras", "🎎 Figuras", "#6b4fa0"), ("Blind Boxes", "🎁 Blind Boxes", "#b8892b"), ("Peluches", "🧸 Peluches", "#b23a2e"),
              ("Model Kits", "🤖 Model Kits", "#2f6fa8"), ("Outros", "✨ Outros", "#4d5a66")]
    slug_t = lambda t: re.sub(r"[^a-z]", "", t.lower())
    presentes = {d["tipo"] for d in lista_p}
    filtro_p = PR.filtro_duplo([(d, [slug_t(d["tipo"])]) for d in lista_p], [(slug_t(k), h, c) for k, h, c in CATS_A if k in presentes],
                               "Filtra por categoria", card)
    tops = "".join(f'<a href="/{k}/">{html.escape(fr[k]["nome"])}</a>' for k in ativos[:12])
    corpo = (f'<p class="intro-cat">Não sabes o que oferecer a um fã de anime? Juntámos tudo o que está disponível agora na Weatherlight: escolhe a categoria e depois o preço. '
             f'A lista atualiza-se sozinha. Compra na <a href="{P.loja_url(P.LOJA + "/", UTM)}"{P.NOVA}>loja online</a>, com envio para todo o país, ou passa pela loja em Évora.</p>\n'
             f'{filtro_p}\n'
             f'<section class="sec"><h2>Prendas por anime</h2><nav class="gnav">{tops}</nav></section>\n{pedido_html()}\n'
             f'<section class="box sabias"><p class="m">🎁 Procuras prendas para outros fãs? Vê o <a href="{NOV}/prendas/"{P.NOVA}>Guia de Prendas Weatherlight</a>: cartas colecionáveis, Gundam e TTRPGs.</p></section>\n'
             f'<section class="box faq"><h2>Perguntas sobre prendas</h2>{P.faq(PRENDAS_FAQ)}</section>\n{duvidas_html()}\n'
             f'<p class="ver"><a class="insc" href="/">← Anime em Évora</a></p>')
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": "Prendas de anime em Évora — Weatherlight", "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": P.produto_ld(d, ld_loja)}
                                                                for i, d in enumerate(misturar(sem_gunpla)[:60])]}},
        {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in PRENDAS_FAQ]}]}
    im = site.get("prendas", {})
    escrever(saida, "prendas/index.html", casca("Prendas de anime em Évora | Ideias de Natal por preço na Weatherlight",
             "Ideias de prendas de anime para o Natal, por preço (até 15 €, 30 €, 50 € e para colecionadores): figuras, Blind Boxes e peluches disponíveis agora na Weatherlight, em Évora.",
             url, cab("Prendas de anime <em>em Évora</em>", "Ideias para o Natal, por preço, na Weatherlight, em Évora",
                      '<a href="/">Anime em Évora</a> › Prendas', im.get("src"), im.get("foco", "50% 50%")),
             PR.CSS_BANNER + corpo, ld, (BASE + im["src"]) if im.get("src") else "", js))
    urls.append(url)

    # ---- English ----
    url = BASE + "/en/"
    end = ld_loja.get("address", {})
    def card_en(d):
        c = card(d); t = d["tipo"]
        return c.replace(f'>{html.escape(t)}</span></span>', f'>{html.escape(P.TIPO_EN.get(t, t))}</span></span>', 1).replace('Pré-venda', 'Pre-order')
    novos_en = sorted(sem_gunpla, key=lambda d: d.get("data", ""), reverse=True)[:12]
    tiles = "".join(cartao_anime(fr[k], len(por[k]), site, rodape=f'{len(por[k])} in store') for k in ativos[:15])
    faq_en = [
        ("Are the figures official?", "Yes. Every figure at Weatherlight is an official, licensed product from authorised manufacturers."),
        ("What is the difference between a Prize Figure and a Scale Figure?", "Prize Figures were made as prizes for Japanese arcade machines and offer great value, ideal to start a collection. Scale Figures follow a set scale (1/7, 1/8…) with more detail and finer finishes."),
        ("How do Blind Boxes work?", "It's a sealed box: you only find out which figure you got when you open it. Some series have a rarer Secret figure."),
        ("Can I buy in the shop in Évora?", "Yes. Everything on this page is in stock right now: visit us in Évora's historic centre or order online with shipping across Portugal."),
    ]
    corpo = (f'<section class="sec"><h2>Pick your anime</h2><div class="animes">{tiles}</div>'
             f'<p class="m small">Each anime page is in Portuguese, but product names are in English.</p></section>\n'
             f'<section class="sec"><h2>Just arrived</h2><div class="grid">{"".join(card_en(d) for d in novos_en)}</div></section>\n'
             f'{pedido_html("en")}\n<section class="box faq"><h2>Questions</h2>{P.faq(faq_en)}</section>\n'
             f'<p class="ver"><a class="insc" href="https://eventos.weatherlightgames.pt/en/"{P.NOVA}>🏰 Visiting Weatherlight in Évora</a>'
             f'<a class="insc" href="/">🇵🇹 Versão portuguesa</a></p>')
    cab_en = (f'<header class="home">\n  <div class="wrap">\n    <span class="eyebrow">In stock now · Évora</span>\n'
              f'    <h1>Anime <em>in Évora</em></h1>\n'
              f'    <p class="sub">Figures, Blind Boxes and plushies at Weatherlight, your hobby shop in Évora, Alentejo</p>\n'
              f'    <p class="lede">Visiting Évora? Weatherlight is a hobby shop in the historic centre with official anime figures, Blind Boxes, plushies and Model Kits. '
              f'This page shows only what is in stock right now and updates itself whenever something new arrives.</p>\n'
              f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span><span>{P.TELEFONE}</span>'
              f'<a href="{ld_loja.get("hasMap", "")}"{P.NOVA}>📍 Map</a><a href="{P.loja_url(P.LOJA + "/", UTM)}"{P.NOVA}>Online shop</a>'
              f'<a href="{P.INSTAGRAM}"{P.NOVA}>Instagram</a><a href="/" hreflang="pt" lang="pt">🇵🇹 Português</a></div>\n  </div>\n</header>')
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": "Anime in Évora — Weatherlight", "url": url, "inLanguage": "en", "about": {"@id": ld_loja["@id"]},
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": P.produto_ld(d, ld_loja)} for i, d in enumerate(novos_en)]}},
        {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq_en]}]}
    escrever(saida, "en/index.html", casca("Anime in Évora | Figures, Blind Boxes and plushies at Weatherlight",
             "Official anime figures, Blind Boxes and plushies in stock now at Weatherlight, a hobby shop in Évora's historic centre (Alentejo, Portugal).",
             url, cab_en, corpo, ld, "", js, lingua="en", alt={"pt": BASE + "/", "en": url}))
    urls.append(url)

    # ---- sitemap, robots, llms.txt ----
    escrever(saida, "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
             + "".join(f"  <url><loc>{u}</loc><lastmod>{hoje}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    escrever(saida, "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    escrever(saida, "llms.txt", "# Anime em Évora — Weatherlight Games & Collectibles\n\n"
             "> Produtos de anime disponíveis na Weatherlight, loja de hobby em Évora (Alentejo, Portugal): figuras, Blind Boxes, peluches e Model Kits. "
             "Loja física e online (envios para todo o país).\n\n## Animes\n\n"
             + "".join(f"- [{fr[k]['nome']} em Évora]({BASE}/{k}/): {len(por[k])} produtos disponíveis\n" for k in ativos)
             + f"\n## Mais\n\n- [Prendas de anime por preço]({BASE}/prendas/)\n- [Anime in Évora (English)]({BASE}/en/)\n- [Novidades Weatherlight]({NOV}/)\n- [Eventos e torneios]( https://eventos.weatherlightgames.pt/)\n- [Loja online](https://www.weatherlightgames.pt/)\n")
    # páginas de animes que deixaram de ter stock: ficam com aviso e ligação para a página principal
    for k in fr:
        if k not in por and os.path.exists(os.path.join(saida, k, "index.html")):
            escrever(saida, f"{k}/index.html", casca(f"{fr[k]['nome']} em Évora | Anime na Weatherlight", f"Produtos de {fr[k]['nome']} na Weatherlight, em Évora.",
                     f"{BASE}/{k}/", cab(f"{html.escape(fr[k]['nome'])} <em>em Évora</em>", "De momento esgotado, na Weatherlight, em Évora",
                                          f'<a href="/">Anime em Évora</a> › {html.escape(fr[k]["nome"])}'),
                     '<section class="box"><p class="m">De momento não temos produtos deste anime disponíveis. Vê os outros animes ou as novidades da loja.</p>'
                     '<p class="lks2"><a class="insc" href="/">← Todos os animes</a></p></section>', None).replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1))
    print(f"Anime: {len(disp)} produtos disponíveis, {len(ativos)} animes com página.")
    return ativos, por


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--saida", required=True)
    gerar(os.path.abspath(a.parse_args().saida))
