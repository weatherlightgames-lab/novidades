"""Guia de Prendas Weatherlight (novidades.weatherlightgames.pt/prendas/).

Página principal com quatro caminhos (cartas colecionáveis, anime, Gundam, TTRPGs), uma página para as
cartas com uma secção por jogo, uma página por jogo (para pesquisas como "prenda pokémon évora") e uma
página para os TTRPGs. Os produtos vêm de bot/prendas_produtos.json, que o bot junta e atualiza sozinho.
Chamado por pagina.gerar(); devolve a lista de endereços para o sitemap.
"""
import datetime as dt, html, json, os, re

import pagina as P

AQUI = os.path.dirname(os.path.abspath(__file__))
DISP = ("InStock", "LimitedAvailability", "PreOrder", "BackOrder", "")
ANIME = "https://anime.weatherlightgames.pt"
GUNDAM = "https://gundam.weatherlightgames.pt"
UTM = "utm_source=novidades&utm_medium=site&utm_campaign=prendas"

JOGOS = [  # id, nome, regex no nome, página de eventos
    ("pokemon", "Pokémon TCG", r"pok[eé]mon", "pokemon"), ("magic", "Magic: The Gathering", r"magic", "magic"),
    ("one-piece", "One Piece Card Game", r"one piece", "one-piece"), ("riftbound", "Riftbound", r"riftbound", "riftbound"),
    ("yu-gi-oh", "Yu-Gi-Oh!", r"yu-?gi-?oh", "yu-gi-oh"), ("lorcana", "Disney Lorcana", r"lorcana", None),
    ("digimon", "Digimon Card Game", r"digimon", "digimon"), ("gundam", "Gundam Card Game", r"gundam card game", "gundam"),
    ("star-wars-unlimited", "Star Wars: Unlimited", r"star wars", None), ("cyberpunk", "Cyberpunk TCG", r"cyberpunk", "cyberpunk"),
    ("weiss-schwarz", "Weiss Schwarz", r"weiss", None), ("union-arena", "Union Arena", r"union arena", None),
]
ORDEM_TCG = [("Para começar", r"starter|start deck|beginner|welcome deck|jumpstart|trainer kit|battle academy|league battle deck|ultimate deck|advance deck|structure deck|challenger deck|commander deck|precon"),
             ("Para abrir", r"booster|bundle|collection|elite trainer|tin|box|play booster|collector|set"),
             ("Outros", r".")]
FAIXAS = [("Até 15 €", 0, 15), ("Até 30 €", 15, 30), ("Até 50 €", 30, 50), ("Para colecionadores", 50, 10 ** 6)]
TTRPG = [("Livros e jogos de RPG", r"handbook|manual|guide|guia|core|rulebook|regras|starter set|essentials|campaign|campanha|adventure|aventura|book|livro|daggerheart|pathfinder|cyberpunk red|cthulhu|kit"),
         ("Dados", r"dice|dados|d20|d6"),
         ("Para o mestre de jogo e para a mesa", r"screen|ecr[ãa]|bag|saco|tray|torre|tower|map|mapa|token|card|cartas|condition|.")]
DADOS_RX = r"dice|dados|game-master|gm-screen|dice-bag|dice-tray"

# Preço: botões rápidos (acumulativos: "Até 30 €" inclui os de 15 €) + barra deslizante com dois pontos.
PASSOS = [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500]
ATALHOS = [("Até 15 €", 0, 15), ("Até 30 €", 0, 30), ("Até 50 €", 0, 50), ("Para colecionadores", 50, None)]


def filtro_preco(precos):
    """HTML do filtro de preço: atalhos + barra (só até ao preço mais alto que existe)."""
    top = max(precos) if precos else 0
    passos = [v for v in PASSOS if v < top] + [int(-(-top // 10) * 10) if top else 10]
    at = "".join(f'<button type="button" class="p" data-lo="{lo}" data-hi="{hi if hi is not None else "max"}" aria-pressed="false">{n}</button>'
                 for n, lo, hi in ATALHOS if lo < top)
    return ('<div class="flt"><p class="flt-t">E agora escolhe o preço</p>'
            f'<div class="filtros-p" role="group" aria-label="Filtrar por preço"><button type="button" class="p" data-lo="0" data-hi="max" aria-pressed="true">Todos os preços</button>{at}</div>'
            f'<div class="slp" data-passos="{",".join(map(str, passos))}"><div class="slp-b"><span class="slp-f"></span>'
            f'<input type="range" class="slp-lo" min="0" max="{len(passos) - 1}" value="0" step="1" aria-label="Preço mínimo">'
            f'<input type="range" class="slp-hi" min="0" max="{len(passos) - 1}" value="{len(passos) - 1}" step="1" aria-label="Preço máximo"></div>'
            '<p class="slp-t" aria-live="polite">Todos os preços</p></div></div>')


CSS_SLIDER = (".slp{max-width:30rem;margin:.6rem auto 0;width:100%}.slp-b{position:relative;height:1.6rem}"
              ".slp-b::before{content:'';position:absolute;left:0;right:0;top:50%;height:4px;margin-top:-2px;border-radius:2px;background:var(--line)}"
              ".slp-f{position:absolute;top:50%;height:4px;margin-top:-2px;border-radius:2px;background:#b23a2e}"
              ".slp input{position:absolute;left:0;top:0;width:100%;height:1.6rem;margin:0;background:none;pointer-events:none;-webkit-appearance:none;appearance:none}"
              ".slp input::-webkit-slider-thumb{pointer-events:auto;-webkit-appearance:none;width:1.25rem;height:1.25rem;border-radius:50%;background:#fff;border:2px solid #b23a2e;box-shadow:0 2px 6px rgba(0,0,0,.18);cursor:grab}"
              ".slp input::-moz-range-thumb{pointer-events:auto;width:1.1rem;height:1.1rem;border-radius:50%;background:#fff;border:2px solid #b23a2e;box-shadow:0 2px 6px rgba(0,0,0,.18);cursor:grab}"
              ".slp input::-moz-range-track{background:none}.slp input:focus-visible::-webkit-slider-thumb{outline:2px solid #2f4f5a;outline-offset:2px}"
              ".slp-t{margin:.35rem 0 0;text-align:center;font-weight:500;color:#b23a2e;font-size:.95rem}")

# Um só JavaScript para todos os filtros de prendas (categoria + preço por valor)
JS_FILTRO = ("(function(){var N=12,lim=N,b=[].slice.call(document.querySelectorAll('.filtros-j .fj')),all=b[0],sel=new Set(),"
             "pb=[].slice.call(document.querySelectorAll('.filtros-p .p')),cs=[].slice.call(document.querySelectorAll('#sug .np')),"
             "sl=document.querySelector('.slp'),P=sl.dataset.passos.split(',').map(Number),L=P.length-1,iLo=sl.querySelector('.slp-lo'),iHi=sl.querySelector('.slp-hi'),"
             "fi=sl.querySelector('.slp-f'),tx=sl.querySelector('.slp-t'),lo=0,hi=L;"
             "function eur(v){return v+' €'}"
             "function idx(v){if(v==='max')return L;v=+v;for(var i=0;i<=L;i++)if(P[i]>=v)return i;return L}"
             "function ap(){b.forEach(function(x){x.setAttribute('aria-pressed',x===all?String(!sel.size):String(sel.has(x.dataset.g)))});"
             "document.querySelector('.filtros-j').classList.toggle('sel',sel.size>0);"
             "iLo.value=lo;iHi.value=hi;fi.style.left=(lo/L*100)+'%';fi.style.right=(100-hi/L*100)+'%';"
             "var vLo=P[lo],vHi=hi===L?1e9:P[hi];"
             "tx.textContent=lo===0&&hi===L?'Todos os preços':lo===0?'Até '+eur(P[hi]):hi===L?'A partir de '+eur(P[lo]):'Entre '+eur(P[lo])+' e '+eur(P[hi]);"
             "pb.forEach(function(x){x.setAttribute('aria-pressed',String(idx(x.dataset.lo)===lo&&idx(x.dataset.hi)===hi))});"
             "var ok=cs.filter(function(c){var t=(c.dataset.j||'').split(' '),v=+c.dataset.v;return(!sel.size||t.some(function(x){return sel.has(x)}))&&v>=vLo&&v<=vHi});"
             "cs.forEach(function(c){c.hidden=true});ok.slice(0,lim).forEach(function(c){c.hidden=false});"
             "document.getElementById('mais').parentNode.hidden=ok.length<=lim;"
             "document.getElementById('conta').textContent=ok.length?(ok.length+(ok.length===1?' sugestão':' sugestões')):'';"
             "document.getElementById('sem-p').hidden=ok.length>0}"
             "b.forEach(function(x){x.addEventListener('click',function(){if(x===all)sel.clear();else if(sel.has(x.dataset.g))sel.delete(x.dataset.g);else sel.add(x.dataset.g);lim=N;ap()})});"
             "pb.forEach(function(x){x.addEventListener('click',function(){lo=idx(x.dataset.lo);hi=idx(x.dataset.hi);lim=N;ap()})});"
             "iLo.addEventListener('input',function(){lo=Math.min(+iLo.value,hi-1);lim=N;ap()});"
             "iHi.addEventListener('input',function(){hi=Math.max(+iHi.value,lo+1);lim=N;ap()});"
             "document.getElementById('mais').addEventListener('click',function(){lim+=N;ap()});ap()})();")


LOGO = {"pokemon": ("poke", "#a8781a"), "magic": ("magic", "#8a5a2b"), "one-piece": ("op", "#b23a2e"), "yu-gi-oh": ("ygo", "#6b3fa0"),
        "riftbound": ("rift", "#1f6f8b"), "digimon": ("digi", "#2c6fd1"), "gundam": ("gundam", "#4d5a66"), "cyberpunk": ("cyber", "#b0287a"),
        "lorcana": ("lorcana", "#5a4fa0"), "star-wars-unlimited": (None, "#3a3f44"), "weiss-schwarz": (None, "#b4386f"), "union-arena": (None, "#c45a1a")}


def filtro_duplo(itens, cats, titulo_cat="Filtra por jogo", card=None, vazio="Experimenta outra escolha ou fala connosco: vemos o que conseguimos encomendar."):
    """Filtro em dois passos, igual em todas as páginas de prendas: primeiro a categoria (vários), depois o preço (um).
    itens: lista de (produto, [chaves de categoria]); cats: [(chave, html do botão, cor)]. Mostra 12 de cada vez.
    Devolve o HTML com o CSS e o JavaScript incluídos."""
    card = card or P.card
    cartoes = "".join(card(d).replace('<article class="np"', f'<article class="np" data-j="{" ".join(ks)}" data-v="{d["preco"]:.2f}"', 1) for d, ks in itens)
    chips = "".join(f'<button type="button" class="fj" data-g="{k}" aria-pressed="false" style="--gc:{c}">{h}</button>' for k, h, c in cats)
    js = JS_FILTRO
    return (P.PRAZO_HTML + f'<style>{CSS_FILTRO}</style>'
            f'<div class="flt"><p class="flt-t">{titulo_cat} <span>· podes escolher vários</span></p><div class="filtros-j" role="group" aria-label="{titulo_cat}">'
            f'<button type="button" class="fj f-all" data-g="all" aria-pressed="true" style="--gc:#2f4f5a"><img src="https://novidades.weatherlightgames.pt/img/logos-jogos/wl.webp" alt="">Todos</button>{chips}</div></div>\n'
            f'{filtro_preco([d["preco"] for d, _ in itens])}'
            f'<p class="m conta" id="conta"></p><div class="grid" id="sug">{cartoes}</div>'
            f'<p class="lks2 mais"><button type="button" class="insc" id="mais">Ver mais sugestões</button></p>'
            f'<section class="box" id="sem-p" hidden><p class="m">Não há sugestões para esta escolha. {vazio}</p></section><script>{js}</script>')


def carregar():
    try: cat = json.load(open(os.path.join(AQUI, "prendas_produtos.json")))
    except (FileNotFoundError, ValueError): cat = []
    out = []
    for d in cat:
        if d.get("stock", "InStock") not in DISP or not d.get("nome"): continue
        try: d["preco"] = float(d.get("preco"))
        except (TypeError, ValueError): continue
        slug = d["url"].rsplit("/", 1)[-1]
        t = P.tipo(d["nome"])
        if re.search(DADOS_RX, slug) or t == "TTRPGs": d["grupo"] = "ttrpg"
        elif t == "TCG": d["grupo"] = "tcg"
        elif t == "Acessórios": d["grupo"] = "acessorios"
        else: continue
        d["tipo"] = "TTRPGs" if d["grupo"] == "ttrpg" and t != "Acessórios" else t
        n = d["nome"].lower()
        d["jogo"] = next((j[0] for j in JOGOS if re.search(j[2], n)), None)
        out.append(d)
    return out


def grelha(lista):
    return f'<div class="grid">{"".join(P.card(d) for d in lista)}</div>' if lista else ""


def mistura(lista, chave):
    grupos = {}
    for d in sorted(lista, key=lambda d: d.get("data", ""), reverse=True): grupos.setdefault(d.get(chave), []).append(d)
    out, filas = [], sorted(grupos.values(), key=len, reverse=True)
    while any(filas):
        for f in filas:
            if f: out.append(f.pop(0))
    return out


def por_preco(lista, chave, n=12):
    sec, nav = "", ""
    for i, (nome, mn, mx) in enumerate(FAIXAS):
        gl = mistura([d for d in lista if mn < d["preco"] <= mx], chave)[:n]
        if gl:
            nav += f'<a href="#p{i}">{nome}<span>{len([d for d in lista if mn < d["preco"] <= mx])}</span></a>'
            sec += f'<section class="dia sec" id="p{i}"><h3 class="gr">{nome}</h3>{grelha(gl)}</section>'
    return sec, nav


def cab(titulo, sub, crumbs, img, foco="50% 50%"):
    return P.cab_faixa(titulo, sub, crumbs, img, foco)


def migalhas(*p):
    return " › ".join(['<a href="/">Novidades Weatherlight</a>', '<a href="/prendas/">Guia de Prendas</a>'] + list(p))


def faq_ld(url, itens):
    return {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r)}} for q, r in itens]}


def colecao(nome, url, lista, ld_loja):
    return {"@type": "CollectionPage", "name": nome, "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
            "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": P.produto_ld(d, ld_loja)} for i, d in enumerate(lista[:40])]}}


def escrever(rel, titulo, desc, cabecalho, corpo, ld_extra, ld_loja, og=""):
    url = f"{P.BASE}/{rel}"
    ld = {"@context": "https://schema.org", "@graph": [ld_loja] + [x(url) if callable(x) else x for x in ld_extra]}
    P.escrever(rel + "index.html", P.casca(titulo, desc, url, cabecalho, P.PRAZO_HTML + corpo, ld, og, P.JS_FOTOS + P.JS_FILTROS).replace("</style>", CSS + "</style>", 1))
    return url


CSS_BANNER = "<style>body .faixa{height:calc(clamp(110px,13vw,190px) + 120px)!important}</style>"  # banner baixo, igual em todas as páginas de prendas
CSS = ("body .faixa{height:calc(clamp(110px,13vw,190px) + 120px)!important}"
       ".caminhos{display:grid;grid-template-columns:repeat(auto-fit,minmax(12.5rem,1fr));gap:.8rem;margin:0 0 2.2rem}"
       ".caminho{display:grid;grid-template-rows:9rem auto;background:var(--paper);border:1px solid var(--line);border-radius:10px;overflow:hidden;text-decoration:none;color:inherit}"
       ".caminho:hover{border-color:var(--sea-2)}.caminho img{width:100%;height:9rem;object-fit:cover;object-position:50% 30%;display:block}"
       ".caminho span{padding:.8rem 1rem;display:grid;gap:.25rem}.caminho small{color:var(--sea-2);font-size:.72rem;text-transform:uppercase;letter-spacing:.05em}"
       ".caminho strong{font-weight:500;font-size:1.08rem}.caminho em{font-style:normal;color:var(--muted);font-size:.85rem;line-height:1.4}"
       ".gnav{display:flex;flex-wrap:wrap;gap:.4rem;margin:0 0 1.6rem}.gnav a{border:1px solid var(--line);background:var(--paper);border-radius:999px;padding:.35rem .8rem;text-decoration:none;color:inherit;font-size:.85rem}"
       ".gnav a:hover{border-color:var(--sea-2)}.gnav span{color:var(--muted);font-size:.78rem;margin-left:.3rem}"
       ".gr{font-weight:500;font-size:1.05rem;margin:0 0 .5rem}.gr a{color:inherit}.gr small{color:var(--muted);font-weight:400;font-size:.8rem;margin-left:.3rem}"
       ".sabias{border-left:3px solid var(--brass)}.lks2{display:flex;flex-wrap:wrap;gap:.5rem}"
       ".gnav.precos{justify-content:center}.np[hidden],.faixa-p[hidden]{display:none}")

CSS_FILTRO = (".lks2.mais{display:flex}.np[hidden]{display:none}.flt{display:grid;gap:.55rem;margin:0 0 1.4rem}.flt-t{margin:0;text-align:center;font-size:.75rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}.flt-t span{text-transform:none;letter-spacing:.02em;font-size:.85rem}"
       ".filtros-j{display:flex;flex-wrap:wrap;justify-content:center;gap:.5rem}"
       ".filtros-j .fj{text-decoration:none;position:relative;display:flex;align-items:center;justify-content:center;gap:.4rem;width:7.4rem;height:3.6rem;padding:.45rem .7rem;background:#eef3f3;border:1.5px solid var(--gc);border-radius:10px;color:#1f3d47;font:500 .9rem inherit;cursor:pointer;transition:opacity .15s,transform .15s,box-shadow .15s,filter .15s}"
       ".filtros-j .fj img{display:block;max-width:100%;max-height:2.15rem;object-fit:contain}.filtros-j .f-all img{max-height:1.7rem}"
       ".filtros-j .fj:hover{transform:translateY(-1px);box-shadow:0 6px 14px -8px var(--gc)}"
       ".filtros-j .fj[aria-pressed=true]{box-shadow:0 0 0 1px var(--gc),0 8px 18px -10px var(--gc)}"
       ".filtros-j .fj[aria-pressed=true]::after{content:'✓';position:absolute;top:-.5rem;right:-.5rem;width:1.15rem;height:1.15rem;border-radius:50%;background:var(--gc);color:#fff;font:600 .7rem/1.15rem sans-serif;text-align:center}"
       ".filtros-j.sel .fj[aria-pressed=false]{opacity:.5;filter:grayscale(.7)}.filtros-j.sel .fj[aria-pressed=false]:hover{opacity:.85;filter:none}"
       ".filtros-p{display:flex;flex-wrap:wrap;justify-content:center;gap:.4rem}.filtros-p .p{border:1.5px solid var(--line);background:var(--paper);border-radius:999px;padding:.4rem .95rem;font:inherit;font-size:.9rem;cursor:pointer;color:inherit}"
       ".filtros-p .p:hover{border-color:#b23a2e}.filtros-p .p[aria-pressed=true]{background:#b23a2e;border-color:#b23a2e;color:#fff}"
       ".conta{text-align:center;margin:.2rem 0 1rem;font-size:.85rem}.mais{justify-content:center;margin-top:1rem}.mais[hidden]{display:none}#mais{cursor:pointer;font:inherit}"
              "@media(max-width:560px){.filtros-j{gap:.4rem}.filtros-j .fj{width:calc((100% - 1.2rem)/4);height:2.9rem;padding:.3rem .35rem;border-radius:8px;font-size:.75rem}.filtros-j .fj img{max-height:1.55rem}}")
CSS_FILTRO += CSS_SLIDER
CSS += CSS_FILTRO

FAQ_GERAL = [
    ("Não sei o que oferecer. Podem ajudar?", "Claro! Passa pela loja, em Évora, e diz-nos do que a pessoa gosta: ajudamos-te a escolher. Também nos podes perguntar pelo Instagram ou por e-mail."),
    ("Até quando posso encomendar para a prenda chegar antes do Natal?",
     f"Em Portugal Continental, enviamos por DHL: encomenda até {P.PRAZO_NATAL['continente']} de dezembro. Nos Açores e na Madeira, enviamos por CTT Expresso: encomenda até {P.PRAZO_NATAL['ilhas']} de dezembro. "
     f"Depois dessas datas, podes encomendar online e levantar na loja, em Évora, até dia {P.PRAZO_NATAL['loja']}."),
    ("Posso comprar online e levantar na loja?", "Sim. Na loja online escolhes envio para todo o país ou levantamento na loja, em Évora, sem custos de envio."),
    ("E se a prenda não for a certa?", "Tens 14 dias, a contar da receção, para devolver. Vê as condições na página <a href=\"/primeira-compra/\">Primeira compra</a>."),
]


def faq_jogo(nome):
    return [(f"Qual é a melhor prenda para um fã de {nome}?",
             f"Para quem está a começar, um baralho pré-construído (Starter Deck ou equivalente) é a escolha mais segura: dá para jogar logo. "
             f"Para quem já joga, Boosters ou uma Booster Box do set mais recente. Sleeves, Deck Boxes e Playmats são prendas certeiras para qualquer jogador."),
            (f"Onde posso jogar {nome} em Évora?", "Na Weatherlight, com eventos todas as semanas. As datas estão no nosso calendário de eventos.")] + FAQ_GERAL[:1]


def gerar(ld_loja):
    hoje = dt.date.today()
    prod = carregar()
    tcg = [d for d in prod if d["grupo"] == "tcg"]
    acess = [d for d in prod if d["grupo"] == "acessorios"]
    rpg = [d for d in prod if d["grupo"] == "ttrpg"]
    jogos_ok = [j for j in JOGOS if len([d for d in tcg if d["jogo"] == j[0]]) >= 6]
    for j in JOGOS:  # jogos ainda com poucas sugestões: a página reencaminha para a lista dos TCGs
        if j not in jogos_ok:
            P.escrever(f"prendas/{j[0]}/index.html", '<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><title>Prendas de cartas</title>'
                       f'<link rel="canonical" href="{P.BASE}/prendas/cartas/"><meta name="robots" content="noindex">'
                       '<meta http-equiv="refresh" content="0; url=/prendas/cartas/"></head><body><a href="/prendas/cartas/">Prendas de cartas colecionáveis</a></body></html>')
    urls = []
    contactos = (f'<p class="lks2"><a class="insc" href="{P.loja_url(P.LOJA + "/", UTM)}"{P.NOVA}>🛒 Loja online</a>'
                 f'<a class="insc" href="{P.INSTAGRAM}"{P.NOVA}>📸 Pergunta-nos no Instagram</a><a class="insc" href="/vens-de-fora/">📍 Como chegar</a></p>')
    voltar = '<p class="lks2"><a class="insc" href="/prendas/">🎁 Voltar ao Guia de Prendas</a></p>'

    # ---- página principal ----
    caminhos = [
        ("/prendas/cartas/", "/img/prendas/cartas-natal.webp", "Para os fãs de", "Cartas Colecionáveis", f"Pokémon, Magic, One Piece, Riftbound e mais: Starter Decks, Boosters e acessórios · {len(tcg) + len(acess)} ideias"),
        (f"{ANIME}/prendas/", "/img/prendas/anime-natal.webp", "Para os fãs de", "Anime", "Figuras, Blind Boxes e peluches de One Piece, Frieren, Jujutsu Kaisen e muitos mais"),
        (f"{GUNDAM}/prendas/", "/img/prendas/gundam-natal.webp", "Para os fãs do", "Universo Gundam", "Gunpla, Gundam Card Game e Gundam Assemble, do primeiro kit ao colecionador"),
        ("/prendas/ttrpg/", "/img/prendas/ttrpg-natal.webp", "Para os fãs de", "TTRPGs", f"Livros de D&D e outros RPGs, dados e acessórios para a mesa · {len(rpg)} ideias"),
    ]
    cam = "".join(f'<a class="caminho" href="{h}"{P.NOVA if h.startswith("http") else ""}><img src="{i}" alt="" loading="lazy">'
                  f'<span><small>{a}</small><strong>{b}</strong><em>{c}</em></span></a>' for h, i, a, b, c in caminhos)
    jogos_nav = "".join(f'<a class="fj" href="/prendas/{j[0]}/" title="{html.escape(j[1])}" style="--gc:{LOGO.get(j[0], (None, "#4d5a66"))[1]}">'
                        + (f'<img src="/img/logos-jogos/{LOGO[j[0]][0]}.webp" alt="{html.escape(j[1])}">' if LOGO.get(j[0], (None,))[0] else html.escape(j[1])) + '</a>'
                        for j in jogos_ok)
    corpo = (f'<p class="intro-cat">O Natal está à porta e não sabes o que oferecer? Juntámos as melhores ideias da Weatherlight, a tua loja de hobby em Évora, '
             f'para quem gosta de cartas colecionáveis, anime, Gundam ou RPGs de mesa. Tudo o que vês está disponível agora, e as listas atualizam-se sozinhas.</p>\n'
             f'<div class="caminhos">{cam}</div>\n'
             + f'<section class="box sabias"><h2>Compra online ou passa pela loja</h2><p class="m">Na loja online tens envio para todo o país ou levantamento grátis na loja, em Évora. '
             f'Se preferires ver ao vivo, estamos no centro de Évora e ajudamos-te a escolher.</p>{contactos}</section>\n'
             f'<section class="box faq"><h2>Perguntas sobre prendas</h2>{P.faq(FAQ_GERAL)}</section>')
    urls.append(escrever("prendas/", "Guia de Prendas de Natal | Weatherlight, loja de hobby em Évora",
                         "Guia de Prendas de Natal da Weatherlight, em Évora: ideias para fãs de cartas colecionáveis (Pokémon, Magic, One Piece), anime, Gundam e TTRPGs, por jogo e por preço.",
                         cab("Guia de Prendas <em>Weatherlight</em> 🎄", "❄️ Ideias de Natal para todos os fãs, na tua loja de hobby em Évora", '<a href="/">Novidades Weatherlight</a> › Guia de Prendas',
                             "/img/prendas/banner.webp", "50% 45%"),
                         corpo, [lambda u: faq_ld(u, FAQ_GERAL)], ld_loja, f"{P.BASE}/img/prendas/banner.webp"))

    # ---- cartas colecionáveis: filtro por jogo (como no calendário) e sugestões por preço ----
    todos = tcg + acess
    presentes = [j for j in JOGOS if any(d["jogo"] == j[0] for d in todos)]
    chips = "".join(f'<button type="button" class="fj" data-g="{j[0]}" aria-pressed="false" title="{html.escape(j[1])}" style="--gc:{LOGO.get(j[0], (None, "#4d5a66"))[1]}">'
                    + (f'<img src="/img/logos-jogos/{LOGO[j[0]][0]}.webp" alt="{html.escape(j[1])}">' if LOGO.get(j[0], (None,))[0] else html.escape(j[1].split(":")[0]))
                    + '</button>' for j in presentes)
    chips += '<button type="button" class="fj" data-g="acessorios" aria-pressed="false" style="--gc:#2f7a6b">🛡️ Acessórios</button>'
    filtro = (f'<div class="flt"><p class="flt-t">Filtra por jogo <span>· podes escolher vários</span></p><div class="filtros-j" role="group" aria-label="Filtrar por jogo">'
              f'<button type="button" class="fj f-all" data-g="all" aria-pressed="true" style="--gc:#2f4f5a"><img src="/img/logos-jogos/wl.webp" alt="">Todos</button>{chips}</div></div>')
    def faixa_de(d): return next(i for i, (_, mn, mx) in enumerate(FAIXAS) if mn < d["preco"] <= mx)
    def marca(d):
        tags = " ".join(x for x in [d["jogo"] or "outros", "acessorios" if d["grupo"] == "acessorios" else ""] if x)
        return P.card(d).replace('<article class="np"', f'<article class="np" data-j="{tags}" data-v="{d["preco"]:.2f}"', 1)
    ordem = mistura(sorted(todos, key=lambda d: (not re.search(ORDEM_TCG[0][1], d["nome"], re.I), d.get("data", ""))), "jogo")
    precos = filtro_preco([d['preco'] for d in todos])
    sec = (f'{precos}<p class="m conta" id="conta"></p><div class="grid" id="sug">{"".join(marca(d) for d in ordem)}</div>'
           f'<p class="lks2 mais"><button type="button" class="insc" id="mais">Ver mais sugestões</button></p>')
    links_j = "".join(f'<a href="/prendas/{j[0]}/">{j[1]}</a>' for j in jogos_ok)
    js_f = JS_FILTRO
    corpo = (f'<p class="intro-cat">Para quem joga ou coleciona cartas: baralhos para começar, Boosters para abrir na noite de Natal e acessórios que qualquer jogador agradece. '
             f'Escolhe o jogo e depois o preço. Se não sabes qual, um Starter Deck e umas sleeves nunca falham.</p>\n{filtro}\n'
             f'{sec}\n'
             f'<section class="box" id="sem-p" hidden><p class="m">Não há sugestões para esta escolha. Experimenta outro jogo ou fala connosco: vemos o que conseguimos encomendar.</p></section>\n'
             + (f'<section class="sec"><h2>Página de prendas de cada jogo</h2><nav class="gnav">{links_j}</nav></section>\n' if links_j else "")
             + f'{voltar}\n<section class="box faq"><h2>Perguntas</h2>{P.faq(faq_jogo("cartas colecionáveis")[:1] + FAQ_GERAL)}</section>'
             f'<script>{js_f}</script>')
    urls.append(escrever("prendas/cartas/", "Prendas de Cartas Colecionáveis em Évora | Pokémon, Magic, One Piece na Weatherlight",
                         "Prendas de Natal para fãs de cartas colecionáveis, em Évora: Pokémon TCG, Magic, One Piece, Riftbound, Yu-Gi-Oh!, Lorcana e mais. Filtra por jogo e escolhe por preço na Weatherlight.",
                         cab("Prendas de Cartas Colecionáveis <em>em Évora</em>", "Para quem joga ou coleciona, na Weatherlight, em Évora", migalhas("Cartas Colecionáveis"), "/img/prendas/cartas-natal.webp", "40% 22%"),
                         corpo, [colecao("Prendas de cartas colecionáveis em Évora", P.BASE + "/prendas/cartas/", mistura(tcg, "jogo"), ld_loja),
                                 lambda u: faq_ld(u, faq_jogo("cartas colecionáveis")[:1] + FAQ_GERAL)], ld_loja, f"{P.BASE}/img/prendas/cartas-natal.webp"))

    # ---- cada jogo ----
    for j in jogos_ok:
        gl = [d for d in tcg if d["jogo"] == j[0]]
        aj = [d for d in acess if d["jogo"] == j[0]][:8]
        comecar = sorted([d for d in gl if re.search(ORDEM_TCG[0][1], d["nome"], re.I)], key=lambda d: d["preco"])[:8]
        s_p, n_p = por_preco(gl, "tipo")
        ev = (f'<a class="insc" href="{P.EVENTOS}/{j[3]}/"{P.NOVA}>📅 Eventos de {j[1]} em Évora</a>' if j[3] else "")
        corpo = (f'<p class="intro-cat">Ideias de prendas de {j[1]} disponíveis agora na Weatherlight, em Évora, arrumadas por preço. '
                 f'Para quem está a começar, um baralho pronto a jogar; para quem já joga, Boosters do set mais recente.</p>\n'
                 + (f'<section class="sec"><h2>Para quem está a começar</h2>{grelha(comecar)}</section>\n' if comecar else "")
                 + f'<nav class="gnav">{n_p}</nav>\n{s_p}\n'
                 + (f'<section class="sec"><h2>Acessórios de {j[1]}</h2>{grelha(aj)}</section>\n' if aj else "")
                 + f'<section class="box sabias"><p class="m">Na Weatherlight há eventos de {j[1]} para todos os níveis: uma ótima forma de estrear a prenda.</p>'
                 f'<p class="lks2">{ev}<a class="insc" href="/prendas/cartas/">🃏 Outros jogos de cartas</a><a class="insc" href="/prendas/">🎁 Guia de Prendas</a></p></section>\n'
                 f'<section class="box faq"><h2>Perguntas sobre prendas de {j[1]}</h2>{P.faq(faq_jogo(j[1]))}</section>')
        urls.append(escrever(f"prendas/{j[0]}/", f"Prendas de {j[1]} em Évora | Ideias de Natal na Weatherlight",
                             f"Prendas de Natal de {j[1]} em Évora: Starter Decks, Boosters, Booster Boxes e acessórios disponíveis na Weatherlight, por preço. {len(gl)} ideias.",
                             cab(f"Prendas de {j[1]} <em>em Évora</em>", "Ideias de Natal por preço, na Weatherlight, em Évora", migalhas('<a href="/prendas/cartas/">Cartas</a>', j[1]), "/img/prendas/cartas-natal.webp", "40% 22%"),
                             corpo, [colecao(f"Prendas de {j[1]} em Évora", f"{P.BASE}/prendas/{j[0]}/", gl, ld_loja), lambda u, n=j[1]: faq_ld(u, faq_jogo(n))], ld_loja))

    # ---- TTRPGs: filtro por tipo e depois por preço ----
    TIPOS_T = [("livros", "📚 Livros e jogos", "#8a2b2b"), ("dados", "🎲 Dados", "#2f7a6b"), ("mesa", "🗺️ Para a mesa", "#6b4fa0")]
    for d in rpg: d["sub"] = next((i for i, (_, rx) in enumerate(TTRPG) if re.search(rx, d["nome"], re.I)), 2)
    def faixa_de(d): return next(i for i, (_, mn, mx) in enumerate(FAIXAS) if mn < d["preco"] <= mx)
    cartoes_t = "".join(P.card(d).replace('<article class="np"', f'<article class="np" data-j="{TIPOS_T[d["sub"]][0]}" data-v="{d["preco"]:.2f}"', 1)
                        for d in mistura(rpg, "sub"))
    chips_t = "".join(f'<button type="button" class="fj" data-g="{k}" aria-pressed="false" style="--gc:{c}">{n}</button>'
                      for i, (k, n, c) in enumerate(TIPOS_T) if any(d["sub"] == i for d in rpg))
    precos = filtro_preco([d['preco'] for d in rpg])
    sec = (f'<div class="flt"><p class="flt-t">Escolhe o tipo de prenda <span>· podes escolher vários</span></p><div class="filtros-j" role="group" aria-label="Filtrar por tipo">'
           f'<button type="button" class="fj f-all" data-g="all" aria-pressed="true" style="--gc:#2f4f5a"><img src="/img/logos-jogos/wl.webp" alt="">Todos</button>{chips_t}</div></div>\n'
           f'{precos}<p class="m conta" id="conta"></p><div class="grid" id="sug">{cartoes_t}</div>'
           f'<p class="lks2 mais"><button type="button" class="insc" id="mais">Ver mais sugestões</button></p>'
           f'<section class="box" id="sem-p" hidden><p class="m">Não há sugestões para esta escolha. Experimenta outro preço ou fala connosco: vemos o que conseguimos encomendar.</p></section>')
    faq_t = [("Qual é a melhor prenda para quem quer começar a jogar D&D?", "Um Starter Set ou Essentials Kit: traz regras simplificadas, uma aventura e dados. Para quem já joga, o Player's Handbook ou um conjunto de dados especial."),
             ("Os dados são uma boa prenda?", "São das prendas mais certeiras: todos os jogadores de RPG colecionam dados, e há conjuntos para todos os gostos e preços."),
             ("Há sessões de RPG na Weatherlight?", "Sim, organizamos sessões de TTRPGs na loja. As datas estão no calendário de eventos.")] + FAQ_GERAL[:1]
    corpo = (f'<p class="intro-cat">Para quem passa as noites a lançar dados: livros de Dungeons & Dragons e de outros RPGs de mesa, conjuntos de dados e acessórios '
             f'para jogadores e mestres de jogo, disponíveis agora na Weatherlight, em Évora. Escolhe o tipo e depois o preço.</p>\n{sec}\n'
             f'<section class="box sabias"><p class="m">Queres estrear a prenda? Vê as próximas sessões de RPG no nosso calendário.</p>'
             f'<p class="lks2"><a class="insc" href="{P.EVENTOS}/ttrpg/"{P.NOVA}>📅 Sessões de TTRPG</a><a class="insc" href="/prendas/">🎁 Guia de Prendas</a></p></section>\n'
             f'<section class="box faq"><h2>Perguntas sobre prendas de RPG</h2>{P.faq(faq_t)}</section><script>{js_f}</script>')
    urls.append(escrever("prendas/ttrpg/", "Prendas de RPG em Évora | D&D, dados e TTRPGs na Weatherlight",
                         "Prendas de Natal para fãs de RPG de mesa em Évora: livros de Dungeons & Dragons, Daggerheart e outros TTRPGs, conjuntos de dados e acessórios na Weatherlight.",
                         cab("Prendas de TTRPGs <em>em Évora</em>", "D&D, dados e tudo para a mesa, na Weatherlight, em Évora", migalhas("TTRPGs"), "/img/prendas/ttrpg-natal.webp", "70% 45%"),
                         corpo, [colecao("Prendas de TTRPGs em Évora", P.BASE + "/prendas/ttrpg/", rpg, ld_loja), lambda u: faq_ld(u, faq_t)], ld_loja, f"{P.BASE}/img/prendas/ttrpg-natal.webp"))
    return urls


def cartao_home():
    """Cartão para a página principal das novidades, de 15 de novembro a 25 de dezembro."""
    h = dt.date.today()
    if not ((h.month == 12 and h.day <= 25) or (h.month == 11 and h.day >= 15)): return ""
    return ('<a class="natal" href="/prendas/"><span class="natal-im"></span><span class="natal-t"><strong>🎁 Guia de Prendas de Natal Weatherlight</strong>'
            '<small>Ideias para fãs de cartas colecionáveis, anime, Gundam e TTRPGs →</small></span></a>')


CSS_HOME = (".natal{display:grid;grid-template-columns:9rem 1fr;align-items:center;background:var(--paper);border:1px solid var(--line);border-left:3px solid #b23a2e;border-radius:8px;overflow:hidden;text-decoration:none;color:inherit;margin:0 0 1.6rem}"
            ".natal:hover{border-color:#b23a2e}.natal-im{height:4.6rem;background:url(/img/prendas/banner.webp) 50% 45%/cover no-repeat}"
            ".natal-t{padding:.6rem 1rem;display:grid;gap:.15rem}.natal-t strong{font-weight:500}.natal-t small{color:var(--muted);font-size:.8rem}")
