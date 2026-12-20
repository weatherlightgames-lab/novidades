#!/usr/bin/env python3
"""Gera o site gundam.weatherlightgames.pt (repositório weatherlightgames-lab/gundam).

Usa o catálogo que o bot das novidades junta (bot/gundam_produtos.json), o aspeto das novidades e do
site de anime, e os eventos do calendário (series.json e futuros.json). Corre no GitHub Actions do
repositório gundam:
    python3 _nov/bot/gundam_site.py --saida . --cal _cal
A configuração própria do site (imagens) está em <saida>/config.json.
"""
import argparse, datetime as dt, html, json, os, re, sys, unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pagina as P  # noqa: E402
import anime_site as A  # noqa: E402

BASE = "https://gundam.weatherlightgames.pt"
NOV = "https://novidades.weatherlightgames.pt"
EV = "https://eventos.weatherlightgames.pt"
ANIME = "https://anime.weatherlightgames.pt"
UTM = "utm_source=gundam&utm_medium=site&utm_campaign=gundam"
A.UTM = UTM  # os cartões de produto do site de anime passam a levar a origem certa
DISP = ("InStock", "LimitedAvailability", "PreOrder", "BackOrder", "")
DIAS = {"Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3, "Friday": 4, "Saturday": 5, "Sunday": 6}
DIA_PT = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MES_PT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
JOGO_NOME = {"gundam": "Gundam Card Game", "assemble": "Gundam Assemble"}
JOGO_PASTA = {"gundam": "gundam", "assemble": "gundam-assemble"}


# ---------------- graus de Gunpla ----------------
GRAUS = [
    {"id": "entry-grade", "nome": "Entry Grade", "curto": "EG", "rx": r"\bentry grade\b|\beg\b", "escala": "1/144", "altura": "cerca de 13 cm",
     "tempo": "cerca de 1 hora", "nivel": "Iniciante",
     "txt": "O ponto de partida ideal. As peças soltam-se à mão, sem alicate, e o kit encaixa por pressão, sem cola nem tinta. "
            "Mesmo assim, ficam muito bem na prateleira e são ótimos para montar com miúdos.",
     "faq": [("O Entry Grade precisa de ferramentas?", "Não. As peças soltam-se da grelha à mão. Um alicate ajuda a deixar o acabamento mais limpo, mas não é obrigatório."),
             ("Qual é a diferença entre Entry Grade e High Grade?", "Os dois são 1/144. O Entry Grade tem menos peças e é mais rápido; o High Grade tem mais detalhe e muito mais modelos à escolha.")]},
    {"id": "hg", "nome": "High Grade", "curto": "HG", "rx": r"\bhg[a-z]*\b", "escala": "1/144", "altura": "cerca de 13 cm",
     "tempo": "1 a 3 horas", "nivel": "Iniciante a intermédio",
     "txt": "O grau mais popular e o que tem mais variedade: quase todos os Mobile Suits existem em HG. Equilibra simplicidade e detalhe, "
            "por isso serve tanto para o primeiro kit como para coleções grandes. Inclui linhas como HGUC (Universal Century), HGCE (Cosmic Era) e HGBF (Build Fighters).",
     "faq": [("O que quer dizer HGUC, HGCE ou HGBF?", "São High Grades de uma série específica: HGUC do Universal Century, HGCE da Cosmic Era (SEED) e HGBF de Gundam Build Fighters. O tamanho e a dificuldade são os mesmos."),
             ("Um HG é bom para começar?", "Sim, é a escolha mais comum para o primeiro Gunpla. Só precisas de um alicate de corte.")]},
    {"id": "rg", "nome": "Real Grade", "curto": "RG", "rx": r"\brg\b", "escala": "1/144", "altura": "cerca de 13 cm",
     "tempo": "4 a 8 horas", "nivel": "Intermédio",
     "txt": "O detalhe de um kit grande no tamanho de um HG. Tem estrutura interna e muitas peças pequenas, por isso pede mais paciência e uma pinça.",
     "faq": [("Real Grade ou Master Grade?", "O RG tem o detalhe concentrado num kit pequeno (1/144); o MG é maior (1/100), com peças mais fáceis de manusear. Para muitos, o MG é mais fácil de montar do que o RG.")]},
    {"id": "mg", "nome": "Master Grade", "curto": "MG", "rx": r"\bmg[a-z]*\b", "escala": "1/100", "altura": "cerca de 18 cm",
     "tempo": "6 a 15 horas", "nivel": "Intermédio a avançado",
     "txt": "Kits maiores, com estrutura interna completa e muita articulação. É o passo natural depois de alguns HG, e o resultado impressiona na prateleira.",
     "faq": [("Preciso de experiência para um Master Grade?", "Ajuda ter montado um ou dois HG antes, mas as instruções são claras. O mais importante é tempo e um bom alicate.")]},
    {"id": "pg", "nome": "Perfect Grade", "curto": "PG", "rx": r"\bpg\b", "escala": "1/60", "altura": "cerca de 30 cm",
     "tempo": "várias dezenas de horas", "nivel": "Avançado",
     "txt": "O topo da Bandai: kits enormes, com estrutura interna detalhada e, em alguns casos, luzes. Um projeto para fins de semana inteiros.",
     "faq": []},
    {"id": "sd", "nome": "SD Gundam", "curto": "SD", "rx": r"\bsd\b|sdcs|sd ex|bb senshi", "escala": "sem escala", "altura": "cerca de 8 a 10 cm",
     "tempo": "menos de 1 hora", "nivel": "Iniciante",
     "txt": "Versões “Super Deformed”, pequenas e cabeçudas. Rápidas, baratas e divertidas: ótimas para prenda ou para montar numa tarde.",
     "faq": []},
]


def grau(nome):
    n = (nome or "").lower()
    if "mgsd" in n: return "sd"
    return next((g["id"] for g in GRAUS if re.search(g["rx"], n)), None)


# ---------------- séries ----------------
SERIES = [
    {"id": "gquuuuuux", "sigla": "GQuuuuuuX", "nome": "GQuuuuuuX", "rx": r"gquuuuuux|\bgq\b|endymion|red gundam|hambrabi|challia|ortega|bocata|gfred|police zaku",
     "txt": "Mobile Suit Gundam GQuuuuuuX (2025) imagina outra história para o Universal Century: e se Zeon tivesse ganho a Guerra de Um Ano? "
            "Kits como o GQuuuuuuX, o Red Gundam e as versões “GQ” dos Zaku, Gelgoog e Rick Dom."},
    {"id": "build", "sigla": "BUILD", "nome": "Gundam Build", "rx": r"\bhgb[fdm]\b|build|amazing exia|denial gundam|papillon|try burning|star burning|lightning gundam|winning gundam",
     "txt": "Gundam Build Fighters, Build Divers e Build Metaverse são séries sobre quem monta e batalha com Gunpla. "
            "Os kits destas séries têm as siglas HGBF, HGBD e HGBM e muitas versões personalizadas de Gundams clássicos."},
    {"id": "turn-a", "sigla": "∀", "nome": "Turn A Gundam", "rx": r"turn a|\bwd-m01\b",
     "txt": "Turn A Gundam (1999) foi criado para os 20 anos do Gundam e passa-se muito depois de todas as outras linhas temporais. O Turn A, com o seu bigode, é um dos Gundams mais reconhecíveis."},
    {"id": "g-gundam", "sigla": "G", "nome": "G Gundam", "rx": r"master gundam|shining gundam|god gundam|burning gundam|fuunsaiki|\bhgfc\b",
     "txt": "Mobile Fighter G Gundam (1994): os países resolvem as disputas num torneio de combate entre Gundams. Shining Gundam, God Gundam e Master Gundam."},
    {"id": "witch-from-mercury", "sigla": "G-Witch", "nome": "The Witch from Mercury", "rx": r"aerial|lfrith|pharact|schwarzette|michaelis|darilbalde|calibarn|beguir|dilanza|heindree|demi trainer|demi barding|witch from mercury|gundvolva",
     "txt": "Mobile Suit Gundam: The Witch from Mercury (2022) segue a Suletta Mercury na Asticassia School of Technology. "
            "Uma das séries que mais trouxe gente nova ao Gunpla, com o Aerial, o Lfrith, o Pharact e o Schwarzette."},
    {"id": "iron-blooded-orphans", "sigla": "IBO", "nome": "Iron-Blooded Orphans", "rx": r"barbatos|gusion|kimaris|flauros|bael\b|astaroth|vidar|graze|schwalbe|hyakuren|lupus|iron-blooded|\bibo\b",
     "txt": "Mobile Suit Gundam: Iron-Blooded Orphans (2015) conta a história do Mikazuki, do Orga e da Tekkadan, em Marte. "
            "O Barbatos e as suas formas Lupus e Lupus Rex são dos kits mais procurados."},
    {"id": "gundam-00", "sigla": "00", "nome": "Gundam 00", "rx": r"\b00\b|exia|dynames|kyrios|virtue|raiser|qan\[?t\]?|quanta|cherudim|arios|seravee",
     "txt": "Mobile Suit Gundam 00 (2007): a Celestial Being usa Gundams com GN Drive para tentar acabar com todas as guerras. Exia, 00 Raiser, Dynames, Kyrios e Virtue."},
    {"id": "wing", "sigla": "WING", "nome": "Gundam Wing", "rx": r"wing gundam|wing zero|deathscythe|heavyarms|sandrock|shenlong|altron|epyon|tallgeese|\bleo\b|endless waltz",
     "txt": "Mobile Suit Gundam Wing (1995) e Endless Waltz: cinco jovens pilotos enviados das colónias para a Terra. Wing Zero, Deathscythe, Heavyarms, Sandrock, Shenlong e o Epyon."},
    {"id": "seed", "sigla": "SEED", "nome": "Gundam SEED", "rx": r"strike|freedom|justice|destiny|legend gundam|aegis|buster gundam|duel|blitz|stargazer|gaia gundam|impulse|akatsuki|murasame|ignited|heine|black knight|shi-ve-a|gyan strom|\bseed\b|astray|providence|\bhgce\b",
     "txt": "Mobile Suit Gundam SEED (2002), SEED Destiny (2004) e o filme SEED Freedom (2024): a guerra entre Naturais e Coordenadores na Cosmic Era. "
            "Strike, Freedom, Justice e Destiny, e os seus kits HGCE."},
    {"id": "g-reconguista", "sigla": "G-Reco", "nome": "Reconguista in G", "rx": r"g-self|g-reco|g-arcane",
     "txt": "Gundam Reconguista in G (2014), de Yoshiyuki Tomino, o criador do Gundam. O G-Self e as suas mochilas (Packs) são a estrela."},
    {"id": "universal-century", "sigla": "U.C.", "nome": "Universal Century", "rx": r"rx-7|rx-0|rx-9|rx-178|zaku|gouf|\bdom\b|gelgoog|gyan|char|sazabi|nu gundam|ν|unicorn|banshee|phenex|sinanju|kshatriya|jegan|hyaku|zeta|\bzz\b|mk-ii|mk-a|qubeley|hi-zack|nemo|kampfer|kaempfer|ez8|ground type|\bgm\b|acguy|zeong|narrative|hathaway|xi gundam|penelope|marasai|f91|crossbone|gustav karl|delta plus|msa-|amx-|ms-0|ms-1|thunderbolt|\bhguc\b",
     "txt": "A linha temporal original, que começou em 1979 com Mobile Suit Gundam e a Guerra de Um Ano entre a Federação da Terra e o Principado de Zeon. "
            "Inclui Zeta, ZZ, Char's Counterattack, Unicorn, Hathaway e muitas mais: o RX-78-2, o Zaku de Char, o Sazabi, o ν Gundam e o Unicorn são daqui."},
]


def serie(nome):
    n = (nome or "").lower()
    return next((s["id"] for s in SERIES if re.search(s["rx"], n)), None)


# ---------------- produtos ----------------
def secao(d):
    s = d["url"].rsplit("/", 1)[-1]
    if s.startswith("gundam-card-game"): return "cartas"
    if s.startswith("gundam-assemble") or "gundam-assemble-color" in s: return "assemble"
    if re.search(r"nipper|sanding|knife|marker|inking|pen-set|tool|action-base|panel|acrysion|top-coat|lixa", s): return "ferramentas"
    if P.tipo(d.get("nome")) == "Model Kits" or s.startswith("model-kit-"): return "gunpla"
    return "figuras"


def carregar(saida, cal):
    try: prod = json.load(open(os.path.join(AQUI, "gundam_produtos.json")))
    except (FileNotFoundError, ValueError): prod = []
    try: site = json.load(open(os.path.join(saida, "config.json")))
    except (FileNotFoundError, ValueError): site = {}
    disp = []
    for d in prod:
        if d.get("stock", "InStock") not in DISP: continue
        d["secao"] = secao(d)
        d["tipo"] = {"gunpla": "Model Kits", "cartas": "TCG", "assemble": "Miniaturas", "ferramentas": "Acessórios"}.get(d["secao"]) or \
            ("Blind Boxes" if re.search(r"blind ?bag|surprise", d.get("nome") or "", re.I) else P.tipo(d.get("nome")))
        if d["tipo"] == "TCG" and re.search(r"sleeve|case|playmat", d.get("nome") or "", re.I): d["tipo"] = "Acessórios"
        d["grau"] = grau(d.get("nome")) if d["secao"] == "gunpla" else None
        d["serie"] = serie(d.get("nome")) if d["secao"] in ("gunpla", "figuras") else None
        disp.append(d)
    ev = eventos(cal)
    return disp, site, ev


DESTAQUES = []  # partes de endereços de produtos a mostrar primeiro (config.json → "destaques")


def recentes(lista, n=None):
    l = sorted(lista, key=lambda d: (any(x in d["url"] for x in DESTAQUES), d.get("data", "")), reverse=True)
    return l[:n] if n else l


def baratos(lista, n):
    return sorted((d for d in lista if isinstance(d.get("preco"), (int, float))), key=lambda d: d["preco"])[:n]


def grelha(lista):
    return f'<div class="grid">{"".join(A.card(d) for d in lista)}</div>' if lista else ""


# ---------------- eventos (do calendário) ----------------
def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def eventos(cal):
    """Eventos de Gundam Card Game e Gundam Assemble marcados no calendário: os da semana publicada (semana.json)
    e os especiais já anunciados (futuros.json). Os regulares das semanas seguintes não entram."""
    if not cal or not os.path.isdir(cal): return []
    ler = lambda f, x: json.load(open(os.path.join(cal, "gerador", f))) if os.path.exists(os.path.join(cal, "gerador", f)) else x
    semana, series, futuros = ler("semana.json", {}), ler("series.json", []), ler("futuros.json", [])
    try: sm = open(os.path.join(cal, "sitemap.xml")).read()
    except FileNotFoundError: sm = ""
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    hoje = dt.date.today().isoformat()
    def url_de(jogo, nome):
        pasta = JOGO_PASTA[jogo]
        reg = next((x for x in series if x.get("jogo") == jogo and nome in x.get("eventos", []) + [x.get("titulo")]), None)
        if reg: return f"{EV}/{reg['slug']}/", False
        sl = slugify(nome)
        return next((u for u in locs if f"/{pasta}/" in u and sl in u), f"{EV}/{pasta}/"), True
    out, vistos = [], set()
    for d in semana.get("dias", []):
        for e in d.get("eventos", []):
            if e.get("jogo") not in JOGO_NOME or d.get("iso", "") < hoje: continue
            url, especial = url_de(e["jogo"], e["evento"])
            out.append({"data": dt.date.fromisoformat(d["iso"]), "hora": e.get("hora", ""), "jogo": e["jogo"], "nome": e["evento"], "preco": e.get("preco"),
                        "url": url, "especial": especial, "arte": e.get("arte"), "inscricao": e.get("inscricao"), "esgotado": e.get("esgotado")})
            vistos.add((d["iso"], e["evento"]))
    for f in futuros:
        if f.get("jogo") not in JOGO_NOME or f.get("iso", "") < hoje or (f["iso"], f["evento"]) in vistos: continue
        url, _ = url_de(f["jogo"], f["evento"])
        out.append({"data": dt.date.fromisoformat(f["iso"]), "hora": f.get("hora", ""), "jogo": f["jogo"], "nome": f["evento"], "preco": f.get("preco"),
                    "url": url, "especial": True, "arte": f.get("arte"), "inscricao": f.get("inscricao"), "esgotado": f.get("esgotado")})
    return sorted(out, key=lambda e: (e["data"], e["hora"]))


def eventos_html(ev, jogo=None, n=4, titulo="Eventos marcados em Évora"):
    lista = [e for e in ev if jogo in (None, e["jogo"])][:n]
    pastas = [JOGO_PASTA[jogo]] if jogo else ["gundam", "gundam-assemble"]
    links = "".join(f'<a class="insc" href="{EV}/{p}/"{P.NOVA}>📅 Todos os eventos de {JOGO_NOME["gundam" if p == "gundam" else "assemble"]}</a>' for p in pastas)
    if not lista:
        return (f'<section class="box"><h2>{titulo}</h2><p class="m">Ainda não há datas anunciadas. Vê o calendário de eventos e segue-nos no '
                f'<a href="{P.INSTAGRAM}"{P.NOVA}>Instagram</a> para saberes em primeira mão.</p><p class="lks2">{links}</p></section>')
    li = ""
    for e in lista:
        d = e["data"]; quando = f"{DIA_PT[d.weekday()].capitalize()}, {d.day} de {MES_PT[d.month - 1]} · {e['hora']}"
        pr = "Gratuito" if not e.get("preco") else P.preco(e["preco"])
        th = f'<img src="{EV}/img/{e["arte"]}-v.jpg" alt="" width="60" height="80" loading="lazy">' if e.get("arte") else '<span></span>'
        extra = " · Esgotado" if e.get("esgotado") else (" · ⭐ Evento especial" if e["especial"] else "")
        insc = (f'<a class="ev-i" href="{e["inscricao"]}"{P.NOVA}>Inscreve-te</a>' if e.get("inscricao") and not e.get("esgotado") else "")
        li += (f'<li class="evl"><a class="ev-a" href="{e["url"]}"{P.NOVA}>{th}<span class="ev-t"><span class="ev-d">{quando}</span><strong>{html.escape(e["nome"])}</strong>'
               f'<span class="ev-j">{JOGO_NOME[e["jogo"]]} · {pr}{extra}</span></span></a>{insc}</li>')
    return f'<section class="sec"><h2>{titulo}</h2><ul class="evs">{li}</ul><p class="lks2">{links}</p></section>'


def eventos_ld(ev, ld_loja):
    out = []
    for e in ev[:10]:
        ini = f'{e["data"].isoformat()}T{e["hora"] or "18:00"}:00'
        out.append({"@type": "Event", "name": f'{e["nome"]} · {JOGO_NOME[e["jogo"]]}', "startDate": ini, "url": e["url"],
                    "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "eventStatus": "https://schema.org/EventScheduled",
                    "location": {"@id": ld_loja["@id"]}, "organizer": {"@id": ld_loja["@id"]},
                    "offers": {"@type": "Offer", "price": e.get("preco") or 0, "priceCurrency": "EUR", "url": e["url"]}})
    return out


# ---------------- moldura ----------------
CSS = (".tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(13rem,1fr));gap:.7rem;margin:0 0 2rem}"
       ".tile{display:grid;grid-template-rows:5.2rem auto;background:var(--paper);border:1px solid var(--line);border-radius:8px;overflow:hidden;text-decoration:none;color:inherit}"
       ".tile:hover{border-color:var(--sea-2)}.tile-im{background-size:cover;background-repeat:no-repeat;display:grid;place-items:center;font-size:1.6rem;color:rgba(255,255,255,.7);letter-spacing:.06em}"
       ".tile-t{padding:.6rem .8rem;display:grid;gap:.15rem}.tile-t strong{font-weight:500}.tile-t small{color:var(--muted);font-size:.8rem;line-height:1.35}"
       ".evs{list-style:none;padding:0;margin:0 0 .8rem;display:grid;gap:.5rem}.evs a{display:grid;gap:.1rem;background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:.6rem .9rem;text-decoration:none;color:inherit}"
       ".evl{position:relative;list-style:none}.evs .ev-a{display:grid;grid-template-columns:60px 1fr;gap:.9rem;align-items:center;padding:.55rem .9rem .55rem .55rem}.ev-a img{width:60px;height:80px;object-fit:cover;border-radius:6px}"
       ".ev-t{display:grid;gap:.1rem}.ev-i{position:absolute;right:.8rem;top:50%;transform:translateY(-50%);border:1px solid var(--line);border-radius:999px;padding:.3rem .8rem;font-size:.8rem;text-decoration:none;color:inherit;background:var(--paper)}.ev-i:hover{border-color:var(--sea-2)}"
       ".evs a:hover{border-color:var(--sea-2)}.ev-d{font-size:.78rem;color:var(--sea-2);text-transform:uppercase;letter-spacing:.04em}.evs strong{font-weight:500}.ev-j{font-size:.8rem;color:var(--muted)}"
       ".ficha{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.5rem;margin:0 0 1.6rem}.ficha div{background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:.55rem .8rem}"
       ".ficha small{display:block;color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.05em}.ficha b{font-weight:500}"
       ".etapas{counter-reset:p;list-style:none;padding:0;margin:0 0 2rem;display:grid;gap:1.4rem}.etapas>li{counter-increment:p;position:relative;padding-left:2.6rem}"
       ".etapas>li:before{content:counter(p);position:absolute;left:0;top:.1rem;width:1.8rem;height:1.8rem;border-radius:50%;background:var(--sea-2);color:#fff;display:grid;place-items:center;font-size:.9rem}"
       ".etapas h2{margin:0 0 .3rem;font-size:1.15rem}.etapas .grid{margin-top:.8rem}"
       ".regras{display:grid;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr));gap:.6rem;margin:.6rem 0 1rem}.regras div{background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:.7rem .9rem}"
       ".regras b{display:block;font-weight:500;margin-bottom:.2rem}.regras span{font-size:.88rem;color:var(--muted)}"
       ".gnav span{color:var(--muted);font-size:.78rem;margin-left:.25rem}"
       ".graus{display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:.7rem;margin:0 0 2rem}"
       ".grau{display:grid;grid-template-columns:4.4rem 1fr;align-items:center;gap:.9rem;background:var(--paper);border:1px solid var(--line);border-left:4px solid var(--c);border-radius:8px;padding:.6rem .8rem .6rem .6rem;text-decoration:none;color:inherit}"
       ".grau:hover{border-color:var(--c)}.grau-s{display:grid;place-items:center;height:4.4rem;border-radius:6px;background:var(--c);color:#fff;font-weight:600;font-size:1.35rem;letter-spacing:.05em}"
       ".grau-t{display:grid;gap:.1rem}.grau-t small{display:inline-block;width:max-content;background:var(--c);color:#fff;border-radius:999px;padding:.08rem .55rem;font-size:.7rem;letter-spacing:.04em;text-transform:uppercase}"
       ".grau-t strong{font-weight:500;font-size:1.02rem}.grau-t span{color:var(--muted);font-size:.8rem}"
       ".galeria{display:grid;grid-template-columns:repeat(auto-fill,minmax(11rem,1fr));gap:.5rem;margin:.6rem 0 .3rem}.galeria img{width:100%;aspect-ratio:4/5;object-fit:cover;border-radius:8px;display:block}"
       ".credito{font-size:.72rem;color:var(--muted);text-align:right;margin:.25rem auto 0;max-width:var(--wrap,72rem);padding:0 1rem}"
       ".tipo{font-family:var(--display,inherit);font-weight:600;font-size:2rem;letter-spacing:.06em;color:#fff;text-shadow:0 2px 12px rgba(0,0,0,.35)}"
       "body .faixa{height:calc(clamp(110px,13vw,190px) + 120px)!important}"
       ".ver div{display:grid;gap:.25rem;align-content:start}.ver img{width:100%;margin:0 0 .45rem;height:8.5rem;object-fit:cover;border-radius:6px;display:block}.ver small{color:var(--sea-2);font-size:.75rem;text-transform:uppercase;letter-spacing:.04em}.ver a{font-size:.85rem}"
       ".uc{margin:.4rem 0 0;padding-left:1.3rem;display:grid;gap:.35rem}.uc b{font-weight:500}"
       ".gl{margin:0;display:grid;gap:.7rem}.gl dt{font-weight:500}.gl dd{margin:.15rem 0 0;color:var(--muted)}.gl dd a{white-space:nowrap}")


def casca(titulo, desc, url, cab, corpo, ld, og="", js="", lingua="pt", alt=None):
    t = A.casca(titulo, desc, url, cab, corpo, ld, og, js, lingua, alt)
    return t.replace('content="Anime WL"', 'content="Gundam WL"').replace("</style>", CSS + "</style>", 1)


def cab(titulo, sub, crumbs, site, chave="banner"):
    imgs = site.get("imagens", {})
    reserva = "gunpla" if chave in {g["id"] for g in GRAUS} | {x["id"] for x in SERIES} else "banner"
    im = imgs.get(chave) or imgs.get(reserva) or imgs.get("banner", {})
    h = A.cab(titulo, sub, crumbs, im.get("src"), im.get("foco", "50% 30%"))
    return h + (f'\n<p class="credito">{html.escape(im["credito"])}</p>' if im.get("credito") else "")


def migalhas(*partes):
    return " › ".join(['<a href="/">Gundam em Évora</a>'] + list(partes))


COR_GRAU = {"entry-grade": "#3f8f5a", "hg": "#2f6fa8", "rg": "#b23a2e", "mg": "#6b4fa0", "pg": "#b8892b", "sd": "#d0732c"}


def workshop_html(site):
    fotos = site.get("workshop", [])
    if not fotos: return ""
    gal = "".join(f'<img src="{f["src"]}" alt="{html.escape(f["alt"])}" loading="lazy">' for f in fotos)
    return (f'<section class="sec" id="workshop"><h2>Workshop de Iniciação aos Model Kits no Évora Anime</h2>'
            f'<p class="m">No Évora Anime, a Weatherlight organizou um Workshop de Iniciação aos Model Kits: cada participante montou o seu primeiro Gunpla, '
            f'um Entry Grade Wing Gundam, do zero, sem cola nem tinta, seguindo exatamente os passos deste guia. Os encontros de montagem voltam em 2027, com muitas novidades 👀.</p>'
            f'<div class="galeria">{gal}</div><p class="credito">Fotografia: Carolina Galvão</p></section>\n')


def cartao_grau(g, n):
    """Cartão horizontal de um grau: a sigla num bloco de cor ao lado, como os destaques das Novidades."""
    cor = COR_GRAU.get(g["id"], "#2f6fa8")
    return (f'<a class="grau" href="/gunpla/{g["id"]}/" style="--c:{cor}"><span class="grau-s">{g["curto"]}</span>'
            f'<span class="grau-t"><small>{g["escala"]}</small><strong>{g["nome"]}</strong>'
            f'<span>{g["nivel"]} · {n_txt(n, "kit", "kits")}</span></span></a>')


def tile(href, titulo, sub, site, chave, emoji="🤖"):
    im = site.get("imagens", {}).get(chave, {})
    fundo = (f'background-image:url({im["src"]});background-position:{im.get("foco", "50% 30%")}' if im.get("src")
             else f'background:linear-gradient(135deg,{A.cor(chave)},#13232a)')
    marca = "" if im.get("src") else (f'<b class="tipo">{emoji}</b>' if len(emoji) > 1 and emoji.isascii() else emoji)
    return (f'<a class="tile" href="{href}"><span class="tile-im" style="{fundo}">{marca}</span>'
            f'<span class="tile-t"><strong>{titulo}</strong><small>{sub}</small></span></a>')


def n_txt(n, um="produto", varios="produtos"):
    return f"{n} {um if n == 1 else varios} em stock" if n else "Brevemente na loja"


def faq_ld(url, itens):
    return {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r)}} for q, r in itens]}


def colecao_ld(nome, url, lista, ld_loja):
    return {"@type": "CollectionPage", "name": nome, "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
            "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": P.produto_ld(d, ld_loja)} for i, d in enumerate(lista[:40])]}}


def caixa_loja(texto, botoes):
    return f'<section class="box sabias"><p class="m">{texto}</p><p class="lks2">{"".join(botoes)}</p></section>'


def bt(href, txt, nova=True):
    return f'<a class="insc" href="{href}"{P.NOVA if nova else ""}>{txt}</a>'


def loja(rel):
    return P.loja_url(f"{P.LOJA}/{rel}", UTM)


# ---------------- perguntas ----------------
FAQ_GUNPLA = [
    ("O que é Gunpla?", "São os Model Kits de Gundam (Gundam + Plastic Model), da Bandai. Na Weatherlight, em Évora, tens Entry Grade, High Grade, Real Grade e Master Grade, entre outros."),
    ("Qual é o melhor Gunpla para começar?", "Um Entry Grade (EG) ou um High Grade (HG). Têm instruções claras e montagem simples; alguns fazem-se em cerca de uma hora. Vê o guia <a href=\"/primeiro-gunpla/\">O meu primeiro Gunpla</a>."),
    ("Preciso de cola ou tinta para montar um Gunpla?", "Não. As peças encaixam por pressão (Snap-Fit) e já vêm em plástico colorido. Para começar basta um alicate de corte (Nipper) e uma lima ou esponja abrasiva."),
    ("A Weatherlight organiza encontros de Model Kits?", "Sim! Os encontros de montagem voltam em 2027, com muitas novidades 👀. Anunciamos as datas no Instagram."),
    ("Não encontro o kit que procuro. Conseguem encomendá-lo?", "Sempre que possível, sim. Fala connosco e verificamos a disponibilidade junto dos nossos distribuidores."),
]
FAQ_CARTAS = [
    ("Como começo a jogar Gundam Card Game?", "Com um Starter Deck: é um baralho de 50 cartas pronto a jogar. Depois aparece num evento para iniciantes ou num Pilot Lounge: ensinamos-te as regras."),
    ("Quantas cartas tem um baralho?", "Exatamente 50 cartas (Units, Pilots, Commands e Bases), de no máximo 2 cores e com até 4 cópias de cada carta, mais um Resource Deck de 10 cartas."),
    ("Como me inscrevo nos eventos?", "Na aplicação Bandai TCG+ (precisas de conta). O pagamento faz-se no check-in, ao balcão da loja."),
    ("Quando há Gundam Card Game na Weatherlight?", "Todas as semanas, com o Pilot Lounge à sexta e a Pilot Party ao sábado, e eventos especiais em cada lançamento. As datas estão no calendário de eventos."),
]
FAQ_ASSEMBLE = [
    ("O que é Gundam Assemble?", "É o jogo de miniaturas de Gundam da Bandai. Cada jogador comanda um Squad de Mobile Suits num mapa com terreno e resolve os ataques com dados."),
    ("O que preciso para jogar?", "O Starter Set tem tudo para dois jogadores começarem: 6 miniaturas, 6 Unit Cards, 18 Tactics Cards, mapa, terreno, fichas, dados e manual."),
    ("As miniaturas vêm pintadas?", "Não: vêm por pintar, para cada um as personalizar. Montam-se sem cola e as peças soltam-se da grelha à mão. Pintar é opcional, mas faz parte da graça."),
    ("Posso jogar só com o Starter Set?", "Sim. Nas nossas Friendly Battles podes jogar só com as cartas e miniaturas do Starter Set."),
    ("Há eventos de Gundam Assemble em Évora?", "Sim, na Weatherlight: Demo Events para aprender a jogar e Friendly Battles. As datas estão no calendário de eventos."),
]


# ---------------- Fase 3: ver Gundam, glossário, inglês ----------------
VER = [
    {"perfil": "Nunca vi Gundam e quero começar por algo atual", "titulo": "The Witch from Mercury (2022)", "serie": "witch-from-mercury",
     "txt": "Uma história independente, com 24 episódios em duas temporadas. Não precisas de saber nada antes, e é a série que mais trouxe gente nova ao Gundam nos últimos anos."},
    {"perfil": "Gosto de histórias de guerra mais duras", "titulo": "Iron-Blooded Orphans (2015)", "serie": "iron-blooded-orphans",
     "txt": "50 episódios, independente de todas as outras séries. Crianças-soldado em Marte, política e combates corpo a corpo com Mobile Suits pesados."},
    {"perfil": "Quero o clássico, por onde tudo começou", "titulo": "Mobile Suit Gundam (1979)", "serie": "universal-century",
     "txt": "A série original da Guerra de Um Ano, com Amuro Ray e Char Aznable. Se preferires algo mais curto, há a versão em três filmes. Depois seguem-se Zeta Gundam, ZZ e Char's Counterattack."},
    {"perfil": "Quero ação e Mobile Suits espetaculares", "titulo": "Gundam 00 (2007)", "serie": "gundam-00",
     "txt": "Duas temporadas e um filme. Uma organização com quatro Gundams tenta acabar com todas as guerras pela força: um ótimo ponto de entrada."},
    {"perfil": "Adoro personagens e dramas a sério", "titulo": "Gundam SEED (2002)", "serie": "seed",
     "txt": "SEED, SEED Destiny e o filme SEED Freedom (2024). Muito popular, com alguns dos Gundams mais famosos: Strike, Freedom e Justice."},
    {"perfil": "Gosto de séries dos anos 90", "titulo": "Gundam Wing (1995)", "serie": "wing",
     "txt": "Cinco pilotos, cinco Gundams e uma banda sonora que marcou uma geração. Continua em Endless Waltz."},
    {"perfil": "Já vi o original e quero uma surpresa", "titulo": "GQuuuuuuX (2025)", "serie": "gquuuuuux",
     "txt": "12 episódios que imaginam outro desfecho para a Guerra de Um Ano. Aproveita-se muito mais depois de veres a série original."},
    {"perfil": "Monto Gunpla e quero uma série sobre isso", "titulo": "Gundam Build Fighters (2013)", "serie": "build",
     "txt": "25 episódios sobre quem monta e batalha com Gunpla. Leve, divertida e cheia de referências a todas as outras séries."},
]
UC = [("Mobile Suit Gundam", "1979", "A Guerra de Um Ano (ano 0079)"), ("The 08th MS Team", "1996", "A guerra vista do chão, durante a Guerra de Um Ano (OVA)"),
      ("Gundam 0080: War in the Pocket", "1989", "Uma história curta e marcante, no fim da guerra (OVA)"), ("Gundam 0083: Stardust Memory", "1991", "O regresso de Zeon, em 0083 (OVA)"),
      ("Zeta Gundam", "1985", "A guerra Gryps (0087)"), ("Gundam ZZ", "1986", "A primeira guerra de Neo Zeon (0088)"),
      ("Char's Counterattack", "1988", "O confronto final entre Amuro e Char (filme, 0093)"), ("Gundam Unicorn", "2010", "Banagher e o Unicorn (OVA, 0096)"),
      ("Hathaway", "2021", "Filmes, em 0105")]
LINHAS = [("Universal Century", "A linha original: Gundam, Zeta, Unicorn, Hathaway…"), ("Future Century", "G Gundam"), ("After Colony", "Gundam Wing"),
          ("After War", "Gundam X"), ("Correct Century", "Turn A Gundam"), ("Cosmic Era", "SEED e SEED Destiny"), ("Anno Domini", "Gundam 00"),
          ("Advanced Generation", "Gundam AGE"), ("Regild Century", "Reconguista in G"), ("Post Disaster", "Iron-Blooded Orphans"), ("Ad Stella", "The Witch from Mercury")]
FAQ_VER = [
    ("Por onde devo começar a ver Gundam?", "Se nunca viste nada, começa por The Witch from Mercury, Iron-Blooded Orphans ou Gundam 00: são independentes e não precisas de saber nada antes. Se queres o clássico, começa por Mobile Suit Gundam (1979)."),
    ("Tenho de ver as séries de Gundam por ordem?", "Não. Gundam tem várias linhas temporais independentes. Só o Universal Century (a linha original) se vê de preferência por ordem."),
    ("Qual é a série de Gundam mais fácil para começar?", "The Witch from Mercury: é recente, curta (24 episódios) e não depende de nenhuma outra série."),
    ("Preciso de ver Gundam para montar Gunpla ou jogar?", "Não. Muita gente começa pelos kits ou pelos jogos e só depois vê as séries. Mas conhecer a história dá outro gosto ao teu Mobile Suit preferido."),
]
GLOSSARIO = [
    ("Action Base", "Suporte para expor o Gunpla em pose de voo ou de combate.", "/ferramentas/"),
    ("Base (Gundam Card Game)", "Carta que fica em jogo a proteger-te, como a EX Base com que começas cada partida.", "/gundam-card-game/"),
    ("Beam Saber", "A espada de energia dos Mobile Suits, uma das armas mais icónicas de Gundam.", ""),
    ("Decal", "Autocolante de detalhe. Os de água (Water Slide) são mais finos e ficam com aspeto pintado.", "/ferramentas/"),
    ("Entry Grade (EG)", "O grau mais simples de Gunpla, 1/144: as peças soltam-se à mão.", "/gunpla/entry-grade/"),
    ("Gate", "O ponto onde a peça está ligada à grelha. É aí que se corta com o alicate.", "/primeiro-gunpla/"),
    ("Grau (Grade)", "A categoria de um Gunpla, que indica tamanho, detalhe e dificuldade: EG, HG, RG, MG, PG e SD.", "/gunpla/"),
    ("Gundam Assemble", "O jogo de miniaturas de Gundam da Bandai.", "/gundam-assemble/"),
    ("Gundam Card Game", "O jogo de cartas colecionáveis de Gundam da Bandai.", "/gundam-card-game/"),
    ("Gundam Marker", "Marcador feito para Gunpla, para retocar detalhes e fazer panel lining.", "/ferramentas/"),
    ("Gunpla", "Model Kit de Gundam (Gundam + Plastic Model), da Bandai.", "/gunpla/"),
    ("High Grade (HG)", "O grau mais popular de Gunpla, 1/144, com a maior variedade de modelos.", "/gunpla/hg/"),
    ("Inner Frame", "Estrutura interna que existe nos Real Grade, Master Grade e Perfect Grade.", "/gunpla/mg/"),
    ("Kitbash", "Juntar peças de vários kits para criar um Mobile Suit personalizado.", ""),
    ("Marca de corte (Nub)", "O resto de plástico que fica na peça depois de a cortar. Sai com uma lima ou esponja abrasiva.", "/primeiro-gunpla/"),
    ("Master Grade (MG)", "Gunpla 1/100, com estrutura interna completa.", "/gunpla/mg/"),
    ("Mobile Suit", "Os robôs pilotados do universo Gundam. Nem todos são Gundams: o Zaku também é um Mobile Suit.", ""),
    ("Newtype", "Pessoas com capacidades especiais de perceção no Universal Century, como Amuro e Char.", "/ver-gundam/"),
    ("Nipper", "Alicate de corte para soltar as peças da grelha. A única ferramenta indispensável.", "/ferramentas/"),
    ("Panel lining", "Escurecer as linhas entre painéis para dar profundidade ao kit.", "/ferramentas/"),
    ("Perfect Grade (PG)", "O topo dos Gunpla, 1/60, enorme e cheio de detalhe.", "/gunpla/pg/"),
    ("Pilot (Gundam Card Game)", "Carta de personagem que se junta a uma Unit para a tornar mais forte.", "/gundam-card-game/"),
    ("Real Grade (RG)", "Gunpla 1/144 com detalhe de kit grande e estrutura interna.", "/gunpla/rg/"),
    ("Resource", "No Gundam Card Game, as cartas do Resource Deck (10) que pagam o que jogas.", "/gundam-card-game/"),
    ("Runner", "A grelha de plástico onde vêm as peças, identificada por uma letra.", "/primeiro-gunpla/"),
    ("SD (Super Deformed)", "Gunpla pequenos e cabeçudos, rápidos de montar.", "/gunpla/sd/"),
    ("Shield (Gundam Card Game)", "As 6 cartas de proteção com que cada jogador começa.", "/gundam-card-game/"),
    ("Snap-Fit", "Encaixe por pressão: os Gunpla montam-se sem cola.", "/primeiro-gunpla/"),
    ("Squad (Gundam Assemble)", "O grupo de Mobile Suits que cada jogador leva para a batalha.", "/gundam-assemble/"),
    ("Straight build", "Montar o kit tal como vem, sem pintura nem modificações.", "/primeiro-gunpla/"),
    ("Tactics Card", "No Gundam Assemble, cartas com ações especiais que mudam o rumo do combate.", "/gundam-assemble/"),
    ("Topcoat", "Verniz em spray (mate, acetinado ou brilhante) que uniformiza e protege o acabamento.", "/ferramentas/"),
    ("Universal Century", "A linha temporal original de Gundam, iniciada em 1979.", "/series/universal-century/"),
    ("Zeon", "O Principado de Zeon, o lado inimigo da Federação da Terra na série original.", "/ver-gundam/"),
]


def fase3(saida, site, disp, ev, ld_loja, pagina, por_serie, series_ok, gunpla, pedido):
    ok = {s["id"] for s in series_ok}
    # ---- Por onde começar a ver Gundam ----
    cards = ""
    for v in VER:
        n = len(por_serie.get(v["serie"], []))
        link = (f'<a href="/series/{v["serie"]}/">{n_txt(n)} desta série →</a>' if v["serie"] in ok else "")
        im = site.get("imagens", {}).get(v["serie"], {})
        foto = (f'<img src="{im["src"]}" alt="{html.escape(v["titulo"])}" loading="lazy" style="object-position:{im.get("foco", "50% 30%")}">' if im.get("src") else "")
        cards += f'<div>{foto}<small>{html.escape(v["perfil"])}</small><b>{v["titulo"]}</b><span>{v["txt"]}</span>{link}</div>'
    uc = "".join(f'<li><b>{t}</b> <span class="m">({a})</span> · {d}</li>' for t, a, d in UC)
    linhas = "".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in LINHAS)
    corpo = (f'<p class="intro-cat">Gundam tem mais de 45 anos e dezenas de séries, mas não tens de ver tudo nem começar pelo princípio. '
             f'Há várias linhas temporais independentes, por isso podes escolher a que combina contigo. Aqui fica a nossa sugestão, da Weatherlight, em Évora.</p>\n'
             f'<section class="sec"><h2>Escolhe pelo teu gosto</h2><div class="regras ver">{cards}</div></section>\n'
             f'<section class="box"><h2>Universal Century: a ordem da linha original</h2><p class="m">Se começaste pelo clássico e queres continuar, esta é a ordem cronológica, dentro da história, das principais séries e filmes (entre parênteses, o ano de estreia):</p>'
             f'<ol class="uc">{uc}</ol></section>\n'
             f'<section class="box"><h2>As linhas temporais de Gundam</h2><p class="m">Cada linha temporal é um universo à parte: podes ver qualquer uma sem conhecer as outras.</p>'
             f'<div class="regras">{linhas}</div></section>\n'
             f'{caixa_loja("Já escolheste a tua série? Monta o Mobile Suit preferido: vê o guia <a href=\"/primeiro-gunpla/\">O meu primeiro Gunpla</a>.", [bt("/gunpla/", "🤖 Gunpla por série", False), bt("/primeiro-gunpla/", "📖 O meu primeiro Gunpla", False)])}\n'
             f'<section class="box faq"><h2>Perguntas sobre ver Gundam</h2>{P.faq(FAQ_VER)}</section>')
    pagina("ver-gundam/", "Por onde começar a ver Gundam? | Guia da Weatherlight, em Évora",
           "Por onde começar a ver Gundam: que série escolher conforme o teu gosto (Witch from Mercury, Iron-Blooded Orphans, 00, o clássico de 1979), a ordem do Universal Century e as linhas temporais.",
           cab("Por onde começar a <em>ver Gundam</em>?", "O guia da Weatherlight, em Évora, para entrar no universo Gundam", migalhas("Por onde começar a ver Gundam?"), site, "ver"),
           corpo, [lambda u: faq_ld(u, FAQ_VER)], "ver")

    # ---- Glossário ----
    letras = {}
    for t, d, l in sorted(GLOSSARIO, key=lambda x: unicodedata.normalize("NFKD", x[0]).lower()):
        letras.setdefault(t[0].upper(), []).append((t, d, l))
    nav = "".join(f'<a href="#l-{k}">{k}</a>' for k in letras)
    corpo_g = ""
    for k, itens in letras.items():
        corpo_g += f'<section class="sec" id="l-{k}"><h2>{k}</h2><dl class="gl">'
        for t, d, l in itens:
            corpo_g += f'<dt id="{slugify(t)}">{html.escape(t)}</dt><dd>{d}{f" <a href=\"{l}\">Saber mais →</a>" if l else ""}</dd>'
        corpo_g += "</dl></section>"
    corpo = (f'<p class="intro-cat">Os termos que vais ouvir quando montas Gunpla ou jogas Gundam Card Game e Gundam Assemble, explicados de forma simples. '
             f'Falta algum? Pergunta-nos na loja, em Évora.</p>\n<nav class="gnav">{nav}</nav>\n{corpo_g}')
    termos = lambda u: {"@type": "DefinedTermSet", "name": "Glossário Gundam", "url": u, "inLanguage": "pt-PT",
                        "hasDefinedTerm": [{"@type": "DefinedTerm", "name": t, "description": d, "url": f"{u}#{slugify(t)}"} for t, d, _ in GLOSSARIO]}
    pagina("glossario/", "Glossário Gundam | Gunpla, Gundam Card Game e Gundam Assemble explicados",
           "Glossário Gundam: Gunpla, graus (EG, HG, RG, MG, PG), Nipper, panel lining, topcoat, Snap-Fit, Mobile Suit, termos do Gundam Card Game e do Gundam Assemble. Da Weatherlight, em Évora.",
           cab("Glossário <em>Gundam</em>", "Os termos de Gunpla e dos jogos de Gundam, explicados pela Weatherlight", migalhas("Glossário"), site, "glossario"),
           corpo, [termos], "glossario")

    # ---- English ----
    end = ld_loja.get("address", {})
    faq_en = [("Do you sell Gunpla in Évora?", f"Yes. Weatherlight, in Évora's historic centre, has {len(gunpla)} Gundam model kits in stock right now: Entry Grade, High Grade, Real Grade and Master Grade."),
              ("What is the best Gunpla for beginners?", "An Entry Grade or a High Grade kit. No glue or paint needed: parts snap together. All you need is a pair of nippers."),
              ("Can I play Gundam Card Game in Évora?", "Yes, every week at Weatherlight: Pilot Lounge on Fridays and Pilot Party on Saturdays, plus release events. Sign-up is through the Bandai TCG+ app."),
              ("What is Gundam Assemble?", "Bandai's Gundam miniatures game. We run Demo Events to learn and Friendly Battles. The Starter Set has everything two players need.")]
    tiles = "".join([tile("/gunpla/", "Gunpla", f"{len(gunpla)} kits in stock, by grade and series", site, "gunpla", "🤖"),
                     tile("/gundam-card-game/", "Gundam Card Game", "Weekly events, Starter Decks and boosters", site, "cartas", "🃏"),
                     tile("/gundam-assemble/", "Gundam Assemble", "The miniatures game: demos and battles", site, "assemble", "⚔️"),
                     tile("/ferramentas/", "Tools", "Nippers, Gundam Markers, paints, bases", site, "ferramentas", "🛠️")])
    cab_en = (f'<header class="home cf">\n  <div class="wrap">\n    <span class="eyebrow">Gunpla · Gundam Card Game · Gundam Assemble</span>\n'
              f'    <h1>Gundam <em>in Évora</em></h1>\n'
              f'    <p class="sub">The Gundam universe at Weatherlight, your hobby shop in Évora, Alentejo</p>\n'
              f'    <p class="lede">Visiting Évora? Weatherlight is a hobby shop in the historic centre with Gundam model kits (Gunpla), tools and paints, '
              f'and weekly Gundam Card Game and Gundam Assemble events. This page shows only what is in stock right now.</p>\n'
              f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span><span>{P.TELEFONE}</span>'
              f'<a href="{ld_loja.get("hasMap", "")}"{P.NOVA}>📍 Map</a><a href="{loja("")}"{P.NOVA}>Online shop</a><a href="{P.INSTAGRAM}"{P.NOVA}>Instagram</a>'
              f'<a href="/" hreflang="pt" lang="pt">🇵🇹 Português</a></div>\n  </div>\n</header>'
              + (lambda im: f'\n<div class="faixa"><img src="{im["src"]}" alt="" style="object-position:{im.get("foco", "50% 30%")}" fetchpriority="high"></div>' if im.get("src") else "")(site.get("imagens", {}).get("banner", {})))
    def card_en(d):
        t = d["tipo"]
        return A.card(d).replace(f'>{html.escape(t)}</span></span>', f'>{html.escape(P.TIPO_EN.get(t, t))}</span></span>', 1)
    corpo = (f'<div class="tiles">{tiles}</div><p class="m small">Product pages are in Portuguese, but product names are in English.</p>\n'
             f'<section class="sec"><h2>Gunpla just arrived</h2><div class="grid">{"".join(card_en(d) for d in recentes(gunpla, 8))}</div></section>\n'
             f'<section class="box faq"><h2>Questions</h2>{P.faq(faq_en)}</section>\n'
             f'<p class="ver"><a class="insc" href="{EV}/en/"{P.NOVA}>🏰 Visiting Weatherlight in Évora</a><a class="insc" href="{ANIME}/en/"{P.NOVA}>🌸 Anime in Évora</a>'
             f'<a class="insc" href="/">🇵🇹 Versão portuguesa</a></p>')
    url = BASE + "/en/"
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {"@type": "CollectionPage", "name": "Gundam in Évora — Weatherlight", "url": url, "inLanguage": "en",
          "about": {"@id": ld_loja["@id"]}}, faq_ld(url, faq_en)]}
    A.escrever(saida, "en/index.html", casca("Gundam in Évora | Gunpla, Gundam Card Game and Gundam Assemble at Weatherlight",
               f"Gundam in Évora, Portugal: {len(gunpla)} Gunpla model kits in stock, tools and paints, weekly Gundam Card Game and Gundam Assemble events at Weatherlight, in the historic centre.",
               url, cab_en, corpo, ld, "", P.JS_FOTOS, lingua="en", alt={"pt": BASE + "/", "en": url}))
    return url


# ---------------- páginas ----------------
def gerar(saida, cal):
    disp, site, ev = carregar(saida, cal)
    DESTAQUES[:] = site.get("destaques", [])
    ld_loja = P.loja_ld(); ld_loja["@id"] = P.LOJA + "/#loja"
    js = P.JS_FOTOS + P.JS_FILTROS
    gunpla = [d for d in disp if d["secao"] == "gunpla"]
    cartas = [d for d in disp if d["secao"] == "cartas"]
    assemble = [d for d in disp if d["secao"] == "assemble"]
    ferr = [d for d in disp if d["secao"] == "ferramentas"]
    figuras = [d for d in disp if d["secao"] == "figuras"]
    por_grau = {g["id"]: [d for d in gunpla if d["grau"] == g["id"]] for g in GRAUS}
    por_serie = {s["id"]: [d for d in gunpla + figuras if d["serie"] == s["id"]] for s in SERIES}
    series_ok = [s for s in SERIES if len(por_serie[s["id"]]) >= 2]
    urls = []
    og = lambda chave="banner": (BASE + (site.get("imagens", {}).get(chave) or site.get("imagens", {}).get("banner", {})).get("src", "")) if site.get("imagens") else ""

    def pagina(rel, titulo, desc, cabecalho, corpo, ld_extra, chave="banner"):
        url = f"{BASE}/{rel}"
        ld = {"@context": "https://schema.org", "@graph": [ld_loja] + [x(url) if callable(x) else x for x in ld_extra]}
        A.escrever(saida, (rel or "") + "index.html", casca(titulo, desc, url, cabecalho, corpo, ld, og(chave), js))
        urls.append(url)

    pedido = A.pedido_html(anime="Gundam").replace("uma figura que não temos", "um Gunpla ou uma figura que não temos").replace("Pedir uma figura", "Pedir um kit ou figura")
    novos = f'<section class="box sabias"><p class="m">🆕 Tudo o que chega à loja aparece primeiro nas <a href="{NOV}/model-kits/"{P.NOVA}>Novidades Weatherlight</a>.</p></section>'

    # ---- página principal ----
    end = ld_loja.get("address", {})
    im = site.get("imagens", {}).get("banner", {})
    cab_home = (f'<header class="home cf">\n  <div class="wrap">\n    <span class="eyebrow">Gunpla · Gundam Card Game · Gundam Assemble</span>\n'
                f'    <h1>Gundam <em>em Évora</em></h1>\n'
                f'    <p class="sub">O universo Gundam na Weatherlight, a tua loja de hobby em Évora, no Alentejo</p>\n'
                f'    <p class="lede">Model Kits para montar, um jogo de cartas e um jogo de miniaturas com eventos todas as semanas, figuras e tudo o que precisas para começar. '
                f'Mostramos aqui só o que está disponível agora, e a página atualiza-se sozinha sempre que chega algo novo.</p>\n'
                f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span><span>{P.TELEFONE}</span>'
                f'<a href="{loja("")}"{P.NOVA}>Loja online</a><a href="{P.INSTAGRAM}"{P.NOVA}>Instagram</a>'
                f'<a href="{NOV}/"{P.NOVA}>🆕 Novidades</a><a href="{EV}/"{P.NOVA}>📅 Eventos</a><a href="{ANIME}/"{P.NOVA}>🌸 Anime</a>'
                f'<a href="{NOV}/vens-de-fora/"{P.NOVA}>📍 Vens de fora de Évora?</a><a href="/glossario/">📚 Glossário</a><a href="/en/" hreflang="en" lang="en">🇬🇧 English</a></div>\n  </div>\n</header>\n'
                + (f'<div class="faixa"><img src="{im["src"]}" alt="" style="object-position:{im.get("foco", "50% 30%")}" fetchpriority="high"></div>' if im.get("src") else ""))
    portas = "".join([
        tile("/gunpla/", "Gunpla", f"{n_txt(len(gunpla), 'kit', 'kits')} · por grau e por série", site, "gunpla", "🤖"),
        tile("/gundam-card-game/", "Gundam Card Game", "Eventos todas as semanas · Starter Decks e Boosters", site, "cartas", "🃏"),
        tile("/gundam-assemble/", "Gundam Assemble", "O jogo de miniaturas · Demos e Friendly Battles", site, "assemble", "⚔️"),
        tile("/primeiro-gunpla/", "O meu primeiro Gunpla", "Guia passo a passo para começar", site, "guia", "📖"),
        tile("/ferramentas/", "Ferramentas e acabamentos", f"Alicates, lixas, Gundam Markers e bases · {n_txt(len(ferr))}", site, "ferramentas", "🛠️"),
        tile("/ver-gundam/", "Por onde começar a ver Gundam?", "Que série escolher e por que ordem", site, "ver", "📺"),
    ])
    graus_t = "".join(cartao_grau(g, len(por_grau[g["id"]])) for g in GRAUS)
    series_t = "".join(tile(f"/series/{s['id']}/", s["nome"], n_txt(len(por_serie[s["id"]])), site, s["id"], s.get("sigla", s["nome"])) for s in series_ok)
    hoje = dt.date.today()
    natal = ('<a class="natal" href="/prendas/"><span class="natal-im"></span><span class="natal-t"><strong>🎄 Prendas de Gundam para o Natal</strong>'
             '<small>Gunpla, cartas e Gundam Assemble por preço: até 15 €, até 30 €, até 50 € e para colecionadores →</small></span></a>\n'
             ) if (hoje.month == 12 and hoje.day <= 25) or (hoje.month == 11 and hoje.day >= 15) else ""
    corpo = (f'{natal}<div class="tiles">{portas}</div>\n'
             f'{eventos_html(ev)}\n'
             f'<section class="sec"><h2>Gunpla acabados de chegar</h2>{grelha(recentes(gunpla, 8))}'
             f'<p class="lks2">{bt("/gunpla/", "🤖 Ver todos os Gunpla", False)}</p></section>\n'
             + (f'<section class="sec"><h2>Gundam Card Game acabado de chegar</h2>{grelha(recentes([d for d in cartas if d["tipo"] == "TCG"] or cartas, 4))}'
                f'<p class="lks2">{bt("/gundam-card-game/", "🃏 Ver tudo de Gundam Card Game", False)}</p></section>\n' if cartas else "")
             + (f'<section class="sec"><h2>Gundam Assemble acabado de chegar</h2>{grelha(recentes([d for d in assemble if not re.search(r"acrysion|aqueous|\bcolor\b", d["nome"], re.I)] or assemble, 4))}'
                f'<p class="lks2">{bt("/gundam-assemble/", "⚔️ Ver tudo de Gundam Assemble", False)}</p></section>\n' if assemble else "")
             + f'<section class="sec"><h2>Escolhe por grau</h2><div class="graus">{graus_t}</div></section>\n'
             + (f'<section class="sec"><h2>Escolhe por série</h2><div class="tiles">{series_t}</div></section>\n' if series_t else "")
             + (f'<section class="sec"><h2>Figuras e outros produtos de Gundam</h2>{grelha(recentes(figuras, 8))}</section>\n' if figuras else "")
             + f'{pedido}\n<section class="box faq"><h2>Perguntas frequentes sobre Gundam em Évora</h2>{P.faq(FAQ_GUNPLA + FAQ_CARTAS[:1] + FAQ_ASSEMBLE[:1])}</section>\n{novos}')
    pagina("", "Gundam na Weatherlight em Évora | Gunpla, Gundam Card Game e Gundam Assemble",
           f"O universo Gundam na Weatherlight, em Évora: {len(gunpla)} Gunpla em stock (EG, HG, RG, MG), Gundam Card Game e Gundam Assemble com eventos semanais, "
           "ferramentas e figuras, na Weatherlight, loja de hobby no Alentejo.",
           cab_home, corpo, [colecao_ld("Gundam na Weatherlight em Évora", BASE + "/", recentes(gunpla), ld_loja),
                             lambda u: faq_ld(u, FAQ_GUNPLA + FAQ_CARTAS[:1] + FAQ_ASSEMBLE[:1])] + eventos_ld(ev, ld_loja))

    # ---- Gunpla (todos) ----
    seccoes = ""
    nav = "".join(f'<a href="#{g["id"]}">{g["nome"]}<span>{len(por_grau[g["id"]])}</span></a>' for g in GRAUS if por_grau[g["id"]])
    for g in GRAUS:
        gl = recentes(por_grau[g["id"]])
        if gl:
            seccoes += (f'<section class="dia sec" id="{g["id"]}"><h3 class="gr"><a href="/gunpla/{g["id"]}/">{g["nome"]} ({g["curto"]})</a> <small>{len(gl)}</small></h3>'
                        f'<p class="m gr-t">{g["escala"]} · {g["nivel"]} · {g["txt"].split(". ")[0]}.</p>{grelha(gl)}</section>')
    outros = [d for d in gunpla if not d["grau"]]
    if outros: seccoes += f'<section class="dia sec" id="outros"><h3 class="gr">Outros kits <small>{len(outros)}</small></h3>{grelha(recentes(outros))}</section>'
    snav = "".join(f'<a href="/series/{s["id"]}/">{s["nome"]}<span>{len(por_serie[s["id"]])}</span></a>' for s in series_ok)
    corpo = (f'<p class="intro-cat">Todos os Gunpla disponíveis agora na Weatherlight, em Évora, organizados por grau. O grau diz-te o tamanho, o detalhe e a dificuldade do kit: '
             f'se é o teu primeiro, começa por um Entry Grade ou um High Grade e vê o guia <a href="/primeiro-gunpla/">O meu primeiro Gunpla</a>.</p>\n'
             f'<nav class="gnav">{nav}</nav>\n' + (f'<p class="m">Por série:</p><nav class="gnav">{snav}</nav>\n' if snav else "")
             + f'{seccoes}\n{caixa_loja("Para montar precisas de pouco: um alicate de corte e, se quiseres, uma lima. Vê as <a href=\"/ferramentas/\">ferramentas e acabamentos</a>.", [bt("/ferramentas/", "🛠️ Ferramentas", False), bt(loja("category/model-kits-gundam"), "🛒 Gunpla na loja online")])}\n'
             f'{pedido}\n<section class="box faq"><h2>Perguntas frequentes sobre Gunpla</h2>{P.faq(FAQ_GUNPLA)}</section>')
    pagina("gunpla/", "Gunpla em Évora | Model Kits de Gundam por grau na Weatherlight",
           f"{len(gunpla)} Gunpla em stock na Weatherlight, em Évora: Entry Grade, High Grade (HG, HGUC, HGCE), Real Grade e Master Grade. Model Kits de Gundam no Alentejo.",
           cab("Gunpla <em>em Évora</em>", "Model Kits de Gundam por grau, na Weatherlight, em Évora", migalhas("Gunpla"), site, "gunpla"),
           corpo, [colecao_ld("Gunpla em Évora — Weatherlight", BASE + "/gunpla/", recentes(gunpla), ld_loja), lambda u: faq_ld(u, FAQ_GUNPLA)], "gunpla")

    # ---- cada grau ----
    for g in GRAUS:
        gl = recentes(por_grau[g["id"]])
        outros_g = " · ".join(f'<a href="/gunpla/{x["id"]}/">{x["nome"]}</a>' for x in GRAUS if x["id"] != g["id"])
        ficha = "".join(f'<div><small>{k}</small><b>{v}</b></div>' for k, v in
                        [("Escala", g["escala"]), ("Altura", g["altura"]), ("Montagem", g["tempo"]), ("Nível", g["nivel"])])
        faq_g = g["faq"] + FAQ_GUNPLA[2:4]
        corpo = (f'<div class="ficha">{ficha}</div>\n<p class="intro-cat">{g["txt"]}</p>\n'
                 + (f'<section class="sec"><h2>{g["nome"]} disponíveis agora</h2>{A.filtros(gl) if False else ""}{grelha(gl)}</section>\n' if gl else
                    f'<section class="box"><p class="m">Neste momento não temos {g["nome"]} em stock. Fala connosco: vemos se conseguimos encomendar o kit que procuras.</p></section>\n')
                 + f'<p class="m">Outros graus: {outros_g}</p>\n{pedido}\n'
                 + (f'<section class="box faq"><h2>Perguntas sobre {g["nome"]}</h2>{P.faq(faq_g)}</section>' if faq_g else ""))
        pagina(f"gunpla/{g['id']}/", f"{g['nome']} ({g['curto']}) em Évora | Gunpla na Weatherlight",
               f"Gunpla {g['nome']} ({g['curto']}, {g['escala']}) na Weatherlight, em Évora: {len(gl)} kits em stock. {g['txt'].split('. ')[0]}.",
               cab(f"{g['nome']} <em>em Évora</em>", f"Gunpla {g['curto']} {g['escala']}, na Weatherlight, em Évora", migalhas('<a href="/gunpla/">Gunpla</a>', g["nome"]), site, g["id"]),
               corpo, [colecao_ld(f"Gunpla {g['nome']} em Évora", f"{BASE}/gunpla/{g['id']}/", gl, ld_loja)] + ([lambda u, f=faq_g: faq_ld(u, f)] if faq_g else []), g["id"])

    # ---- cada série ----
    for s in series_ok:
        sl = recentes(por_serie[s["id"]])
        outras = " · ".join(f'<a href="/series/{x["id"]}/">{x["nome"]}</a>' for x in series_ok if x["id"] != s["id"])
        corpo = (f'<p class="intro-cat">{s["txt"]}</p>\n<section class="sec"><h2>{s["nome"]} disponível agora</h2>{A.filtros(sl)}{grelha(sl)}</section>\n'
                 + (f'<p class="m">Outras séries: {outras}</p>\n' if outras else "")
                 + f'{pedido}\n<section class="box faq"><h2>Perguntas frequentes</h2>{P.faq(FAQ_GUNPLA[1:3])}</section>')
        pagina(f"series/{s['id']}/", f"Gunpla de {s['nome']} em Évora | Weatherlight",
               f"Gunpla e figuras de {s['nome']} na Weatherlight, em Évora: {len(sl)} produtos em stock. {s['txt'].split('. ')[0]}.",
               cab(f"{s['nome']} <em>em Évora</em>", f"Gunpla e figuras de {s['nome']}, na Weatherlight, em Évora", migalhas('<a href="/gunpla/">Gunpla</a>', s["nome"]), site, s["id"]),
               corpo, [colecao_ld(f"{s['nome']} em Évora", f"{BASE}/series/{s['id']}/", sl, ld_loja)], s["id"])

    # ---- O meu primeiro Gunpla ----
    iniciais = baratos([d for d in gunpla if d["grau"] in ("entry-grade", "hg", "sd")], 4)
    alicates = baratos([d for d in ferr if re.search(r"nipper|tool set|knife", d["nome"], re.I)], 4)
    lixas = baratos([d for d in ferr if re.search(r"sanding|lixa", d["nome"], re.I)], 3)
    markers = baratos([d for d in ferr if re.search(r"marker|inking|pen", d["nome"], re.I)], 4)
    bases = baratos([d for d in ferr if re.search(r"action base", d["nome"], re.I)], 3)
    passos = [
        ("Escolhe o kit", "Escolhe um Mobile Suit de que gostes: vais olhar para ele muitas vezes! Para o primeiro, um <a href=\"/gunpla/entry-grade/\">Entry Grade</a> ou um "
                          "<a href=\"/gunpla/hg/\">High Grade</a> é o ideal: montagem simples, instruções claras e preço acessível.", iniciais),
        ("Junta as ferramentas", "Só precisas mesmo de um alicate de corte (Nipper). Corta as peças da grelha deixando um bocadinho de plástico e depois corta rente à peça: assim não ficam marcas brancas.", alicates),
        ("Monta com calma", "Segue as instruções pela ordem. Cada peça tem uma letra (a grelha) e um número: procura-as antes de cortar. Monta perna a perna e braço a braço, e confirma as peças "
                            "iguais para os dois lados. Um kit HG faz-se numa tarde.", []),
        ("Limpa as marcas", "Os pequenos restos de plástico (as marcas de corte) saem com uma lima ou esponja abrasiva. É opcional, mas faz muita diferença no resultado.", lixas),
        ("Dá-lhe acabamento (opcional)", "Com Gundam Markers podes pintar pequenos detalhes e fazer o “panel lining”: escurecer as linhas entre painéis para dar profundidade. "
                                          "Se correr mal, apaga-se com um pouco de álcool ou com uma borracha.", markers),
        ("Expõe", "Uma Action Base permite pôr o teu Gunpla em pose de voo ou de combate. Depois, é escolher o próximo!", bases),
    ]
    li = "".join(f'<li><h2>{t}</h2><p class="m">{x}</p>{grelha(p)}</li>' for t, x, p in passos)
    erros = [("Cortar rente à peça logo à primeira", "Deixa uma margem e corta duas vezes: evita marcas brancas no plástico."),
             ("Torcer as peças para as soltar", "Corta sempre com o alicate (exceto no Entry Grade, que é feito para soltar à mão)."),
             ("Usar autocolantes com os dedos", "Usa uma pinça ou a ponta de uma faca: os autocolantes ficam direitos e sem gordura."),
             ("Forçar encaixes", "Se uma peça não entra, confirma o número nas instruções: pode estar trocada ou ao contrário.")]
    faq_p = [("Quanto tempo demora a montar um Gunpla?", "Um Entry Grade faz-se em cerca de uma hora e um High Grade em uma a três horas. Um Master Grade pode levar um fim de semana."),
             ("Preciso de pintar o Gunpla?", "Não. O plástico já vem colorido e muitos kits trazem autocolantes. Pintar é opcional, para quem quer personalizar."),
             ("Que ferramentas preciso para começar?", "Um alicate de corte. Uma lima ou esponja abrasiva e uma pinça ajudam, mas não são obrigatórias."),
             ("Posso montar um Gunpla com uma criança?", "Sim! Os Entry Grade são feitos para isso: as peças soltam-se à mão e não há peças cortantes nem cola.")]
    corpo = (f'<p class="intro-cat">Nunca montaste um Gunpla? É mais fácil do que parece: não precisas de cola, nem de tinta, nem de experiência. Em seis passos tens o teu primeiro Mobile Suit na prateleira, '
             f'e na Weatherlight, em Évora, ajudamos-te a escolher.</p>\n<ol class="etapas">{li}</ol>\n'
             f'<section class="box"><h2>Erros comuns no primeiro Gunpla</h2><div class="regras">{"".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in erros)}</div></section>\n'
             f'{caixa_loja(f"Queres encontrar outros fãs de Gunpla? Os nossos encontros de Model Kits voltam em 2027, com muitas novidades 👀. As datas vão estar no nosso <a href=\"{EV}/\"{P.NOVA}>calendário de eventos</a> e no Instagram.", [bt(EV + "/", "📅 Calendário de eventos"), bt(P.INSTAGRAM, "📸 Instagram"), bt("/gunpla/", "🤖 Ver todos os Gunpla", False)])}\n'
             + workshop_html(site)
             + f'<section class="box faq"><h2>Perguntas sobre o primeiro Gunpla</h2>{P.faq(faq_p)}</section>')
    howto = lambda u: {"@type": "HowTo", "name": "Como montar o primeiro Gunpla", "url": u, "inLanguage": "pt-PT",
                       "tool": [{"@type": "HowToTool", "name": "Alicate de corte (Nipper)"}],
                       "step": [{"@type": "HowToStep", "position": i + 1, "name": t, "text": re.sub("<[^>]+>", "", x)} for i, (t, x, _) in enumerate(passos)]}
    pagina("primeiro-gunpla/", "O meu primeiro Gunpla | Guia para começar, na Weatherlight em Évora",
           "Guia passo a passo para montar o primeiro Gunpla: que grau escolher, ferramentas, montagem, marcas de corte, Gundam Markers e erros comuns. Com kits em stock na Weatherlight, em Évora.",
           cab("O meu primeiro <em>Gunpla</em>", "Guia passo a passo para começar, da Weatherlight, em Évora", migalhas("O meu primeiro Gunpla"), site, "guia"),
           corpo, [howto, lambda u: faq_ld(u, faq_p)], "guia")

    # ---- Ferramentas e acabamentos ----
    grupos = [("Cortar", r"nipper|knife|tool set", "Um bom alicate de corte é a única ferramenta indispensável. Os de lâmina única deixam um corte mais limpo."),
              ("Lixar e limpar", r"sanding|lixa|file", "Limas e esponjas abrasivas tiram as marcas de corte e deixam a superfície uniforme."),
              ("Gundam Markers e panel lining", r"marker|inking|pen", "Marcadores feitos para Gunpla: retocam detalhes, pintam pequenas zonas e escurecem as linhas entre painéis."),
              ("Tintas", r"acrysion|color|paint", "Tintas acrílicas de base aquosa, fáceis de usar e de limpar. Também servem para as miniaturas de Gundam Assemble."),
              ("Bases e exposição", r"action base|base", "As Action Bases seguram o Gunpla em pose de voo ou de combate.")]
    usados, sec_f, nav_f = set(), "", ""
    for i, (t, rx, txt) in enumerate(grupos):
        gl = [d for d in ferr if d["url"] not in usados and re.search(rx, d["nome"], re.I)]
        usados |= {d["url"] for d in gl}
        if gl:
            nav_f += f'<a href="#f{i}">{t}<span>{len(gl)}</span></a>'
            sec_f += f'<section class="dia sec" id="f{i}"><h3 class="gr">{t} <small>{len(gl)}</small></h3><p class="m gr-t">{txt}</p>{grelha(baratos(gl, 40))}</section>'
    resto = [d for d in ferr if d["url"] not in usados]
    if resto: sec_f += f'<section class="dia sec"><h3 class="gr">Outros</h3>{grelha(resto)}</section>'
    faq_f = [("Que ferramentas preciso mesmo?", "Só um alicate de corte. O resto (limas, pinça, Gundam Markers) melhora o resultado, mas é opcional."),
             ("O que é panel lining?", "É escurecer as linhas entre os painéis do kit, com um marcador próprio, para dar profundidade e realçar o detalhe. Os excessos limpam-se com uma borracha ou um pouco de álcool."),
             ("Posso usar as tintas no Gundam Assemble?", "Sim. As tintas Acrysion e Aqueous são acrílicas e servem tanto para Gunpla como para as miniaturas de Gundam Assemble.")]
    corpo = (f'<p class="intro-cat">Tudo o que precisas para montar e dar acabamento aos teus Model Kits, disponível agora na Weatherlight, em Évora. Se estás a começar, vê primeiro o guia '
             f'<a href="/primeiro-gunpla/">O meu primeiro Gunpla</a>.</p>\n<nav class="gnav">{nav_f}</nav>\n{sec_f}\n'
             f'<section class="box faq"><h2>Perguntas sobre ferramentas</h2>{P.faq(faq_f)}</section>\n'
             f'<p class="lks2">{bt(loja("category/model-kits-acessorios"), "🛒 Acessórios na loja online")}{bt(NOV + "/guia/", "📖 Guia: o que estou a comprar?")}</p>')
    pagina("ferramentas/", "Ferramentas para Gunpla em Évora | Alicates, Gundam Markers e tintas na Weatherlight",
           f"Ferramentas e acabamentos para Gunpla e Model Kits na Weatherlight, em Évora: alicates de corte, lixas, Gundam Markers, panel lining, tintas e Action Bases. {len(ferr)} produtos em stock.",
           cab("Ferramentas para Gunpla <em>em Évora</em>", "Alicates, lixas, Gundam Markers, tintas e bases, na Weatherlight, em Évora", migalhas("Ferramentas e acabamentos"), site, "ferramentas"),
           corpo, [colecao_ld("Ferramentas para Gunpla em Évora", BASE + "/ferramentas/", ferr, ld_loja), lambda u: faq_ld(u, faq_f)], "ferramentas")

    # ---- Gundam Card Game ----
    atual = sorted((x for x in P.SETS if x["jogo"] == "Gundam Card Game" and not P.set_futuro(x) and not P.set_anterior(x)), key=lambda x: x.get("lancamento", ""))
    atual = atual[-1] if atual else None
    grp = [("Starter Decks: para começar", r"starter deck|ultimate deck", "Baralhos de 50 cartas prontos a jogar. É por aqui que se começa."),
           ("Boosters e Booster Boxes", r"booster", "Para melhorar o baralho e colecionar as cartas de cada set."),
           ("Edições especiais", r"deck build|premium|extra", "Deck Build Boxes, Premium Card Collections e outras edições."),
           ("Sleeves e acessórios", r"sleeve|case|playmat", "Sleeves e caixas oficiais para proteger as cartas.")]
    usados, sec_c = set(), ""
    for t, rx, txt in grp:
        gl = [d for d in cartas if d["url"] not in usados and re.search(rx, d["nome"], re.I)]
        usados |= {d["url"] for d in gl}
        if gl: sec_c += f'<section class="dia sec"><h3 class="gr">{t} <small>{len(gl)}</small></h3><p class="m gr-t">{txt}</p>{grelha(recentes(gl))}</section>'
    resto = [d for d in cartas if d["url"] not in usados]
    if resto: sec_c += f'<section class="dia sec"><h3 class="gr">Outros</h3>{grelha(resto)}</section>'
    regras = [("50 cartas", "O baralho tem exatamente 50 cartas, de no máximo 2 cores, com até 4 cópias de cada."),
              ("Resource Deck", "Um segundo baralho de 10 cartas de Resource: todos os turnos tiras uma para pagar o que jogas."),
              ("Quatro tipos de cartas", "Units (os Mobile Suits), Pilots (que se juntam às Units), Commands e Bases."),
              ("6 Shields e uma Base", "Começas com 6 Shields e uma EX Base a proteger-te. Destrói as defesas do adversário e acerta-lhe para ganhar.")]
    set_txt = (f' O set mais recente é o <a href="{NOV}/sets/{atual["slug"]}/"{P.NOVA}>{html.escape(P.set_nome(atual))}</a>.' if atual else "")
    corpo = (f'<p class="intro-cat">O jogo de cartas colecionáveis de Gundam, da Bandai, junta Mobile Suits e Pilots de todas as séries num só jogo. Na Weatherlight, em Évora, '
             f'joga-se todas as semanas e há sempre lugar para quem está a começar.{set_txt}</p>\n'
             f'{eventos_html(ev, "gundam", 4, "Eventos marcados de Gundam Card Game")}\n'
             f'<section class="box"><h2>Como se joga</h2><div class="regras">{"".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in regras)}</div>'
             f'<p class="m">Queres aprender? Compra um Starter Deck e aparece num Pilot Lounge: ensinamos-te a jogar. As regras completas estão no '
             f'<a href="https://www.gundam-gcg.com/en/rules/"{P.NOVA}>site oficial</a>. Para te inscreveres nos eventos precisas de conta na aplicação Bandai TCG+.</p></section>\n'
             + (f'<section class="sec"><h2>Gundam Card Game disponível agora</h2>{sec_c}</section>\n' if sec_c else "")
             + caixa_loja("Sabias? Os Starter Deck Gundam Assemble Sets trazem um baralho de Gundam Card Game e miniaturas que também servem para jogar "
                          "<a href=\"/gundam-assemble/\">Gundam Assemble</a>.",
                          ([bt(f"{NOV}/sets/{atual['slug']}/", "🆕 " + html.escape(P.set_nome(atual)))] if atual else [])
                          + [bt(loja("brand/gundam-card-game"), "🛒 Gundam Card Game na loja"), bt(f"{EV}/primeira-vez/", "👋 O teu primeiro evento")])
             + f'\n<section class="box faq"><h2>Perguntas sobre Gundam Card Game</h2>{P.faq(FAQ_CARTAS)}</section>')
    pagina("gundam-card-game/", "Gundam Card Game em Évora | Eventos, Starter Decks e Boosters na Weatherlight",
           "Gundam Card Game em Évora: eventos todas as semanas (Pilot Lounge e Pilot Party), Release Events, como se joga, Starter Decks e Boosters em stock na Weatherlight, no Alentejo.",
           cab("Gundam Card Game <em>em Évora</em>", "Eventos todas as semanas e tudo para começar, na Weatherlight, em Évora", migalhas("Gundam Card Game"), site, "cartas"),
           corpo, [colecao_ld("Gundam Card Game em Évora", BASE + "/gundam-card-game/", recentes(cartas), ld_loja), lambda u: faq_ld(u, FAQ_CARTAS)]
           + eventos_ld([e for e in ev if e["jogo"] == "gundam"], ld_loja), "cartas")

    # ---- Gundam Assemble ----
    tintas = [d for d in assemble if re.search(r"color|paint|acrysion|aqueous", d["nome"], re.I)]
    jogo_a = [d for d in assemble if d not in tintas]
    sets_assemble = [d for d in cartas if "assemble" in d["url"]]
    caixa = [("6 miniaturas", "Mobile Suits de cerca de 5 cm, por pintar, que se montam sem cola."), ("Unit Cards e Tactics Cards", "6 Unit Cards e 18 Tactics Cards com as habilidades de cada Mobile Suit."),
             ("Mapa e terreno", "Um mapa de jogo e terreno em cartão, com objetivos de cenário."), ("Fichas e dados", "Tudo para resolver os combates, mais o manual e duas folhas de referência.")]
    corpo = (f'<p class="intro-cat">Gundam Assemble é o jogo de miniaturas de Gundam da Bandai: montas e pintas os teus Mobile Suits e levas um Squad para combates rápidos e táticos num mapa com terreno. '
             f'Mais pequeno e mais rápido do que outros jogos de miniaturas, e o primeiro jogo de miniaturas da Weatherlight, em Évora. Nos eventos, cada jogador traz um Squad de 3 Mobile Suits e 9 Tactics Cards.</p>\n'
             f'{eventos_html(ev, "assemble", 4, "Eventos marcados de Gundam Assemble")}\n'
             f'<section class="box"><h2>O que vem no Starter Set</h2><div class="regras">{"".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in caixa)}</div>'
             f'<p class="m">Tem tudo para dois jogadores começarem a jogar 3 contra 3. Pintar é opcional, mas faz parte da graça: vê as tintas mais abaixo e as '
             f'<a href="/ferramentas/">ferramentas</a>.</p></section>\n'
             + (f'<section class="sec"><h2>Gundam Assemble disponível agora</h2>{grelha(recentes(jogo_a))}</section>\n' if jogo_a else "")
             + (f'<section class="sec"><h2>Tintas para Gundam Assemble</h2>{grelha(tintas)}</section>\n' if tintas else "")
             + (f'<section class="sec"><h2>Starter Deck Gundam Assemble Sets</h2><p class="m">Um baralho de <a href="/gundam-card-game/">Gundam Card Game</a> com miniaturas que também servem para Gundam Assemble.</p>{grelha(sets_assemble)}</section>\n' if sets_assemble else "")
             + caixa_loja("Nunca jogaste? Aparece num Demo Event: ensinamos-te as regras e emprestamos as miniaturas.",
                          [bt(f"{EV}/gundam-assemble/", "📅 Eventos de Gundam Assemble"), bt(loja("category/gundam-assemble"), "🛒 Gundam Assemble na loja")])
             + f'\n<section class="box faq"><h2>Perguntas sobre Gundam Assemble</h2>{P.faq(FAQ_ASSEMBLE)}</section>')
    pagina("gundam-assemble/", "Gundam Assemble em Évora | O jogo de miniaturas de Gundam na Weatherlight",
           "Gundam Assemble em Évora: o jogo de miniaturas de Gundam da Bandai. Como se joga, o que vem no Starter Set, tintas e eventos (Demo Events e Friendly Battles) na Weatherlight, no Alentejo.",
           cab("Gundam Assemble <em>em Évora</em>", "O jogo de miniaturas de Gundam, na Weatherlight, em Évora", migalhas("Gundam Assemble"), site, "assemble"),
           corpo, [colecao_ld("Gundam Assemble em Évora", BASE + "/gundam-assemble/", recentes(assemble), ld_loja), lambda u: faq_ld(u, FAQ_ASSEMBLE)]
           + eventos_ld([e for e in ev if e["jogo"] == "assemble"], ld_loja), "assemble")


    # ---- Prendas de Natal ----
    FAIXAS = [("ate-15", "Até 15 €", 0, 15), ("ate-30", "Até 30 €", 15, 30), ("ate-50", "Até 50 €", 30, 50), ("colecionadores", "Para colecionadores", 50, 10**6)]
    prendas = [d for d in gunpla + cartas + assemble + figuras if d["tipo"] != "Acessórios" and isinstance(d.get("preco"), (int, float))]
    def mistura(l):
        grupos = {}
        for d in sorted(l, key=lambda d: d.get("data", ""), reverse=True): grupos.setdefault(d["secao"], []).append(d)
        out, filas = [], sorted(grupos.values(), key=len, reverse=True)
        while any(filas):
            for f in filas:
                if f: out.append(f.pop(0))
        return out
    import prendas as PR
    CATS_G = [("gunpla", "🤖 Gunpla", "#2f6fa8"), ("cartas", "🃏 Gundam Card Game", "#4d5a66"), ("assemble", "⚔️ Gundam Assemble", "#3c55a5"), ("figuras", "🎎 Figuras", "#6b4fa0")]
    pres = {d["secao"] for d in prendas}
    filtro_p = PR.filtro_duplo([(d, [d["secao"]]) for d in mistura(prendas)], [c for c in CATS_G if c[0] in pres], "Filtra por categoria", A.card)
    kit_ini = baratos([d for d in ferr if re.search(r"nipper|tool set", d["nome"], re.I)], 4)
    faq_n = [("Qual é a melhor prenda para um fã de Gundam?", "Um Gunpla do Mobile Suit preferido nunca falha. Se não sabes qual, um Entry Grade ou um High Grade de uma série recente, como The Witch from Mercury ou GQuuuuuuX, é uma aposta segura."),
             ("E para quem nunca montou um Gunpla?", "Um Entry Grade: monta-se sem ferramentas nem cola. Junta um alicate de corte e tens a prenda completa. Vê o guia <a href=\"/primeiro-gunpla/\">O meu primeiro Gunpla</a>."),
             ("E para quem joga Gundam Card Game?", "Um Starter Deck para quem está a começar, ou Boosters e Booster Boxes do set mais recente para quem já joga."),
             ("Posso comprar online e levantar na loja?", "Sim. Na loja online podes escolher envio para todo o país ou levantamento na loja, em Évora.")]
    corpo = (f'<p class="intro-cat">Procuras uma prenda para um fã de Gundam? Juntámos os Gunpla, as cartas de Gundam Card Game, o Gundam Assemble e as figuras disponíveis agora na Weatherlight: '
             f'escolhe a categoria e depois o preço. A lista atualiza-se sozinha. Compra na <a href="{loja("")}"{P.NOVA}>loja online</a>, com envio para todo o país, ou passa pela loja em Évora.</p>\n'
             f'{filtro_p}\n'
             + (f'<section class="sec"><h2>Para completar: um alicate</h2><p class="m">Quem recebe o primeiro Gunpla agradece um alicate de corte, a única ferramenta indispensável.</p>{grelha(kit_ini)}</section>\n' if kit_ini else "")
             + caixa_loja("Procuras prendas para outros fãs? Vê o Guia de Prendas Weatherlight, com ideias para cartas colecionáveis, anime e TTRPGs.", [bt(f"{NOV}/prendas/", "🎁 Guia de Prendas Weatherlight"), bt(f"{ANIME}/prendas/", "🌸 Prendas de anime")])
             + f'\n{pedido}\n<section class="box faq"><h2>Perguntas sobre prendas</h2>{P.faq(faq_n)}</section>')
    pagina("prendas/", "Prendas de Gundam em Évora | Gunpla e cartas para o Natal na Weatherlight",
           "Ideias de prendas de Gundam para o Natal, por preço (até 15 €, 30 €, 50 € e para colecionadores): Gunpla, Gundam Card Game, Gundam Assemble e figuras disponíveis na Weatherlight, em Évora.",
           cab("Prendas de Gundam <em>em Évora</em>", "Ideias para o Natal, por preço, na Weatherlight, em Évora", migalhas("Prendas de Natal"), site, "prendas"),
           corpo, [colecao_ld("Prendas de Gundam em Évora", BASE + "/prendas/", mistura(prendas), ld_loja), lambda u: faq_ld(u, faq_n)], "prendas")
    urls.append(fase3(saida, site, disp, ev, ld_loja, pagina, por_serie, series_ok, gunpla, pedido))

    # ---- sitemap, robots, llms ----
    hoje = dt.date.today().isoformat()
    A.escrever(saida, "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"  <url><loc>{u}</loc><lastmod>{hoje}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    A.escrever(saida, "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    L = [f"# Gundam em Évora — Weatherlight", "",
         "> O universo Gundam na Weatherlight, loja de hobby em Évora (Alentejo, Portugal): Gunpla (Model Kits de Gundam), Gundam Card Game e Gundam Assemble, "
         "com eventos todas as semanas. As páginas mostram só o que está em stock e atualizam-se sozinhas.", "",
         f"- Morada: {end.get('streetAddress', '')}, {end.get('postalCode', '')} Évora · Telefone: {P.TELEFONE}", f"- Loja online: {P.LOJA}", "", "## Páginas", "",
         f"- [Gundam em Évora]({BASE}/)", f"- [Gunpla em Évora, por grau]({BASE}/gunpla/): {len(gunpla)} kits em stock"]
    L += [f"- [{g['nome']} ({g['curto']})]({BASE}/gunpla/{g['id']}/): {g['escala']}, {g['nivel'].lower()}, {len(por_grau[g['id']])} em stock" for g in GRAUS]
    L += [f"- [{s['nome']}]({BASE}/series/{s['id']}/): {len(por_serie[s['id']])} produtos" for s in series_ok]
    L += [f"- [O meu primeiro Gunpla]({BASE}/primeiro-gunpla/): guia passo a passo", f"- [Ferramentas e acabamentos]({BASE}/ferramentas/)",
          f"- [Gundam Card Game em Évora]({BASE}/gundam-card-game/): eventos semanais (Pilot Lounge à sexta, Pilot Party ao sábado)",
          f"- [Gundam Assemble em Évora]({BASE}/gundam-assemble/): o jogo de miniaturas, Demo Events e Friendly Battles",
          f"- [Por onde começar a ver Gundam?]({BASE}/ver-gundam/): que série escolher e a ordem do Universal Century",
          f"- [Glossário Gundam]({BASE}/glossario/)", f"- [Prendas de Gundam por preço]({BASE}/prendas/)", f"- [Gundam in Évora (English)]({BASE}/en/)", "", "## Próximos eventos", ""]
    L += [f"- {e['data'].isoformat()} {e['hora']}: [{e['nome']} — {JOGO_NOME[e['jogo']]}]({e['url']})" for e in ev[:10]] or ["- Ver o calendário de eventos."]
    L += ["", "## Mais", "", f"- [Calendário de eventos]({EV}/)", f"- [Novidades Weatherlight]({NOV}/)", f"- [Anime em Évora]({ANIME}/)"]
    A.escrever(saida, "llms.txt", "\n".join(L) + "\n")
    print(f"Gundam: {len(urls)} páginas; {len(gunpla)} Gunpla, {len(cartas)} cartas, {len(assemble)} Assemble, {len(ferr)} ferramentas, {len(figuras)} figuras; {len(ev)} eventos; séries: {[s['id'] for s in series_ok]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=".")
    ap.add_argument("--cal", default="_cal")
    a = ap.parse_args()
    gerar(a.saida, a.cal)
