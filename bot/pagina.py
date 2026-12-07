"""Site novidades.weatherlightgames.pt: página "Novidades Weatherlight", feed RSS, sitemap e robots.

Lê dados.json (escrito pelo bot de novidades sempre que deteta produtos novos) e gera index.html com o
mesmo visual do calendário de eventos (fontes e estilos guardados em bot/estilo.html; dados da loja em bot/loja.json).
"""
import datetime as dt, html, json, os, re
from email.utils import format_datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://novidades.weatherlightgames.pt"
EVENTOS = "https://eventos.weatherlightgames.pt"
DISCORD = "https://discord.com/channels/685894659855220743/1573781369597861978"
AQUI = os.path.dirname(os.path.abspath(__file__))
LOJA = "https://www.weatherlightgames.pt"
DADOS = os.path.join(RAIZ, "dados.json")
DIAS_PAGINA = 28          # a página inicial mostra as últimas 4 semanas (o resto fica no arquivo)
MAX_DADOS = 3000          # o ficheiro guarda no máximo 3000 produtos (alimenta o arquivo por mês)
SEM = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Ícone e cor de cada tipo nos filtros (cores da família do calendário)
ESTILO_TIPO = {"Figuras": ("🎎", "#6b3fa0"), "Peluches": ("🧸", "#b23a2e"), "Blind Boxes": ("🎁", "#b8860b"),
               "Model Kits": ("🤖", "#4d5a66"), "TCG": ("🃏", "#1f6f8b"), "Acessórios": ("🛡️", "#2c6fd1"),
               "TTRPGs": ("🎲", "#8a5a2b"), "Miniaturas": ("⚔️", "#a8781a"), "Bilhetes": ("🎟️", "#2a8a6e"), "Outros": ("✨", "#46677a")}
# Ordem dos filtros na página
ORDEM = ["TCG", "Acessórios", "Figuras", "Model Kits", "Miniaturas", "TTRPGs", "Blind Boxes", "Peluches", "Bilhetes", "Outros"]

# Tipo do produto a partir do nome (ordem importa: o primeiro que bater ganha)
TIPOS = [
    ("Bilhetes", r"\b(bilhetes?|tickets?)\b"),
    ("Miniaturas", r"\b(miniaturas?|gundam assemble|warhammer|citadel|wizkids|nolzur|reaper|wargam)"),
    ("Peluches", r"\b(plush|peluche)"),
    ("Blind Boxes", r"\b(blind ?box|gashapon|capsule|mystery|caixa surpresa|trading figure)"),
    ("Model Kits", r"\b(model kit|gunpla|gundam accessories|30 ?mm|figure-rise|kotobukiya)"),
    ("Figuras", r"\b(figura|figure|nendoroid|figma|statue|estátua)"),
    ("Acessórios", r"\b(sleeves?|deck ?box|playmat|binder|álbum|album|portfolio|dice|dados|toploader|pages|storage|tapete)"),
    ("TTRPGs", r"\b(daggerheart|dungeons|d&d|rpg|ttrpg|livro|book|manga|mangá)"),
    ("TCG", r"\b(booster|deck|display|bundle|tin|collection|elite trainer|card game|tcg|starter|box)"),
]


def tipo(nome):
    n = (nome or "").lower()
    for t, rx in TIPOS:
        if re.search(rx, n): return t
    return "Outros"


def carregar():
    try: return json.load(open(DADOS))
    except (FileNotFoundError, ValueError): return []


def acrescentar(produtos, quando=None):
    """Junta produtos novos (dicts com url, nome, preco, imagem, stock) ao início do ficheiro."""
    quando = quando or dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    dados = carregar(); urls = {d["url"] for d in dados}
    novos = [{"url": p["url"], "nome": p["nome"], "preco": p.get("preco"), "imagem": p.get("imagem"),
              "imagens": (p.get("imagens") or [])[:6], "marca": p.get("marca"), "gtin": p.get("gtin"),
              "tipo": tipo(p["nome"]), "data": quando} for p in produtos if p["url"] not in urls]
    dados = (novos + dados)[:MAX_DADOS]
    json.dump(dados, open(DADOS, "w"), ensure_ascii=False, indent=1)
    return len(novos)


def quadrado(u):
    """Versão quadrada de 400 px que a Shopkit já gera (muito mais leve que o original)."""
    return re.sub(r"/media/images/(?:thumb/|square/)?", "/media/images/square/", u, count=1)


def fotos(d):
    l = d.get("imagens") or ([d["imagem"]] if d.get("imagem") else [])
    vistos, r = set(), []
    for u in l:
        k = u.rsplit("/", 1)[-1]
        if k not in vistos: vistos.add(k); r.append(u)
    return r


CA = "https://www.weatherlightgames.pt/page/central-de-ajuda-weatherlight"
GL = "https://www.weatherlightgames.pt/page/glossario"
CONVITE = "https://discord.gg/HTCZeJZuVk"
INSTAGRAM = "https://www.instagram.com/weatherlightgames/"
TIKTOK = "https://www.tiktok.com/@weatherlightcollectibles"
TELEFONE = "266 735 119"
NOVA = ' target="_blank" rel="noopener"'
HORARIO_PADRAO = ('<p class="close hor">🕒 Horário da loja: Quarta e Sexta 15:00–23:00 · Quinta, Sábado e Domingo 15:00–20:30 · '
                  'Segunda e Terça encerrados</p>')


def loja_ld():
    """Dados da loja (GameStore), copiados do calendário de eventos."""
    return json.load(open(os.path.join(AQUI, "loja.json")))


def contacto():
    """Contacto de e-mail da loja, tal como está em bot/loja.json."""
    e = loja_ld().get("email", "")
    return f'<a href="mailto:{e}">{e}</a>' if e else "o formulário de contacto da loja online"


def preco(p):
    try: return f"{float(p):.2f} €".replace(".", ",")
    except (TypeError, ValueError): return ""


def lisboa(iso):
    """Data/hora em Lisboa (WET/WEST) sem depender de tzdata."""
    t = dt.datetime.fromisoformat(iso)
    if t.tzinfo is None: t = t.replace(tzinfo=dt.timezone.utc)
    t = t.astimezone(dt.timezone.utc)
    y = t.year
    ini = max(dt.datetime(y, 3, d, 1, tzinfo=dt.timezone.utc) for d in range(25, 32) if dt.date(y, 3, d).weekday() == 6)
    fim = max(dt.datetime(y, 10, d, 1, tzinfo=dt.timezone.utc) for d in range(25, 32) if dt.date(y, 10, d).weekday() == 6)
    return t + dt.timedelta(hours=1 if ini <= t < fim else 0)


def ler(nome, padrao=""):
    try: return open(os.path.join(AQUI, nome)).read()
    except FileNotFoundError: return padrao


def concha():
    """Fontes e estilos do calendário de eventos (cópia em bot/estilo.html, atualizada por sincronizar())."""
    return ler("estilo.html")


def sincronizar():
    """O calendário é a base: copia de lá os estilos e o horário da loja (bot/estilo.html e bot/horario.html)."""
    import urllib.request
    try:
        req = urllib.request.Request(EVENTOS + "/", headers={"User-Agent": "Mozilla/5.0 (WeatherlightNovidades)"})
        t = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    except Exception as e:
        print("Não consegui ler o calendário:", e); return False
    head = t.split("<body")[0]
    estilos = re.findall(r"<style>.*?</style>", head, re.S)
    if not estilos or "--hd-accent" not in "".join(estilos):
        print("O calendário não trouxe os estilos esperados; mantenho os atuais."); return False
    fontes = "\n".join(re.findall(r'<link rel="(?:preconnect|stylesheet)"[^>]*>', head))
    try:  # estilos das páginas interiores (passos, caixas, perguntas frequentes), como na página "Primeira vez"
        req = urllib.request.Request(EVENTOS + "/primeira-vez/", headers={"User-Agent": "Mozilla/5.0 (WeatherlightNovidades)"})
        t2 = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
        estilos += [x for x in re.findall(r"<style>.*?</style>", t2.split("<body")[0], re.S) if x not in estilos]
    except Exception as e:
        print("Sem os estilos das páginas interiores:", e)
    open(os.path.join(AQUI, "estilo.html"), "w").write(fontes + "\n" + "\n".join(estilos) + "\n")
    m = re.search(r'<p class="close hor">.*?</p>', t, re.S)
    if m: open(os.path.join(AQUI, "horario.html"), "w").write(m.group(0) + "\n")
    print("Estilos e horário sincronizados com o calendário.")
    return True


CSS = (".np{display:flex;flex-direction:column;gap:.4rem;background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:.7rem;min-width:0}"
       ".np:hover{border-color:var(--sea-2)}"
       ".phl{display:block;border-radius:6px;overflow:hidden}"
       ".ph{display:block;position:relative;aspect-ratio:1;background:#fff;border-radius:6px;overflow:hidden}"
       ".ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;display:block;transform:scale(1.25);opacity:0;transition:opacity .35s}"
       ".ph img.on{opacity:1}.ph i{display:block;width:100%;height:100%;background:var(--foam)}"
       ".dots{position:absolute;left:0;right:0;bottom:6px;display:flex;justify-content:center;gap:5px}"
       ".dots u{width:6px;height:6px;border-radius:50%;background:var(--line);text-decoration:none}.dots u.on{background:var(--ink)}"
       ".np .tg{display:block}.np .nm strong{font-weight:500;font-size:.95rem;line-height:1.3;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}"
       ".np .price{color:var(--brass)}"
       ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:.8rem}"
       ".dia{margin:0 0 2rem}.dia h2{font:500 1.4rem/1.1 var(--display);text-transform:uppercase;letter-spacing:.03em;margin:0 0 .6rem;display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap}"
       ".dia h2 small{font:400 .85rem var(--mono);color:var(--muted);letter-spacing:.04em}"
       ".lede a{color:var(--hd-ink)}.f .ic{font-size:1.25rem;line-height:1}.flt{margin:0 0 1.6rem}.help{margin:0 0 1.6rem}"
       ".hid{display:none!important}.subs{margin-top:2.5rem}.explora{margin-top:1rem}.ver{margin:.4rem 0 0}"
       ".np .evl{font-size:.8rem;color:var(--link);text-decoration:none;margin-top:.55rem}.np .evl.cl{margin-top:.2rem}"
       ".np .nm{margin-top:.1rem}.np .price{margin-top:.15rem}.intro-cat{margin:0 0 1.6rem;max-width:46rem;color:var(--muted)}.np .evl:hover{text-decoration:underline}"
       ".guia h2 .ic{margin-right:.35rem}.guia .ver{margin:.8rem 0 0}"
       "@media (max-width:640px){.f{flex-direction:column;gap:.1rem;height:3.5rem;line-height:1.1;text-align:center}.f .ic{font-size:1.05rem}}"
       "@media (max-width:480px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}.np{padding:.55rem}}")

JS_FOTOS = ("document.querySelectorAll('.ph.sl').forEach(ph=>{const im=[...ph.querySelectorAll('img')],dt=[...ph.querySelectorAll('.dots u')];let i=0,t=null,x=null,sw=false;"
            "const ir=n=>{i=(n+im.length)%im.length;im.forEach((m,k)=>m.classList.toggle('on',k===i));dt.forEach((m,k)=>m.classList.toggle('on',k===i))};ir(0);"
            "const card=ph.closest('.np');card.addEventListener('mouseenter',()=>{ir(1);t=setInterval(()=>ir(i+1),1100)});card.addEventListener('mouseleave',()=>{clearInterval(t);ir(0)});"
            "ph.addEventListener('touchstart',e=>{x=e.touches[0].clientX;sw=false},{passive:true});"
            "ph.addEventListener('touchend',e=>{const d=e.changedTouches[0].clientX-x;if(Math.abs(d)>30){sw=true;ir(i+(d<0?1:-1))}});"
            "ph.closest('a').addEventListener('click',e=>{if(sw){e.preventDefault();sw=false}})});")
JS_FILTROS = ("const fb=[...document.querySelectorAll('.f')],box=document.querySelector('.filters');"
              "const apl=()=>{const sel=fb.filter(b=>b.dataset.t!=='all'&&b.getAttribute('aria-pressed')==='true').map(b=>b.dataset.t);"
              "fb.find(b=>b.dataset.t==='all')?.setAttribute('aria-pressed',sel.length?'false':'true');box&&box.classList.toggle('sel',sel.length>0);"
              "document.querySelectorAll('.np').forEach(c=>c.classList.toggle('hid',sel.length>0&&!sel.includes(c.dataset.t)));"
              "document.querySelectorAll('.dia').forEach(s=>s.classList.toggle('hid',!s.querySelector('.np:not(.hid)')))};"
              "fb.forEach(b=>b.onclick=()=>{if(b.dataset.t==='all')fb.forEach(x=>x.setAttribute('aria-pressed','false'));"
              "else b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')==='true'?'false':'true');apl()});"
              "const h=decodeURIComponent(location.hash.slice(1));const hb=fb.find(b=>b.dataset.t===h);if(hb){hb.setAttribute('aria-pressed','true');apl()}")


def casca(titulo, desc, url, cabecalho, corpo, ld=None, og="", js="", lingua="pt", alt=None):
    ld_txt = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n' if ld else ""
    alt_txt = "".join(f'<link rel="alternate" hreflang="{k}" href="{v}">\n' for k, v in (alt or {}).items())
    if lingua == "en":
        rodape = (f'<footer>\n  <div class="wrap">\n'
                  f'    <p class="close">Questions? Send us an e-mail ({contacto()}) or a message on <a href="{INSTAGRAM}"{NOVA}>Instagram</a>. 👾</p>\n'
                  f'    <p class="close">Rather see it in person? We have a <a href="{loja_ld().get("hasMap", "")}"{NOVA}>whole shop waiting for you</a> in Évora — come and visit ☁️</p>\n'
                  f'    <p class="close hor">🕒 Opening hours: Wednesday and Friday 3 pm – 11 pm · Thursday, Saturday and Sunday 3 pm – 8:30 pm · Closed on Monday and Tuesday</p></div>\n</footer>')
    else:
      rodape = (f'<footer>\n  <div class="wrap">\n'
              f'    <p class="close">Tens dúvidas? Vê a página da <a href="/primeira-compra/">primeira compra</a>, a <a href="{CA}"{NOVA}>Central de Ajuda</a> '
              f'ou junta-te à nossa comunidade no <a href="{CONVITE}"{NOVA}>Discord</a>! 👾</p>\n'
              f'    <p class="close">Preferes ver ao vivo? Temos uma <a href="{loja_ld().get("hasMap", "")}"{NOVA}>loja inteira ao teu dispor</a> em Évora — vem visitar-nos ☁️</p>\n'
              f'  {ler("horario.html", HORARIO_PADRAO).strip()}</div>\n</footer>')
    og_tag = f'<meta property="og:image" content="{html.escape(og)}">\n' if og else ""
    return f"""<!doctype html>
<html lang="{"en" if lingua == "en" else "pt"}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="msvalidate.01" content="CB472B4C6F1D70A1ECD9B64A98E58EB9">
<title>{html.escape(titulo)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
{alt_txt}
<link rel="alternate" type="application/rss+xml" title="Novidades Weatherlight" href="{BASE}/feed.xml">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#ffffff">
<meta name="apple-mobile-web-app-title" content="Novidades WL">
<meta property="og:type" content="website"><meta property="og:locale" content="{"en_GB" if lingua == "en" else "pt_PT"}"><meta property="og:site_name" content="Weatherlight Games &amp; Collectibles">
<meta property="og:title" content="{html.escape(titulo.split(' | ')[0])}"><meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{url}">
{og_tag}{ld_txt}{concha().strip()}
<style>{CSS}</style>
</head>
<body>
{cabecalho}
<main>
  <div class="wrap">
{corpo}
  </div>
</main>
{rodape}
<script>{js}</script>
{faixa_prendas(url, lingua)}
</body>
</html>
"""


def h1_evora(titulo):
    """'… em Évora' com 'em Évora' na cor de destaque, como 'Weatherlight' na página principal."""
    if "<em>" in titulo: return titulo
    t = html.escape(titulo)
    return t[:-9] + " <em>em Évora</em>" if titulo.endswith(" em Évora") else t


# Prazos de envio para o Natal (DHL no Continente, CTT Expresso nas ilhas). Calculado no browser, para estar sempre certo.
PRAZO_NATAL = {"continente": 18, "ilhas": 15, "loja": 23, "desde": 10}  # a loja fecha a 24
JS_PRAZO = ("<script>(function(){var d=new Date(),n=d.getDate();if(d.getMonth()!=11||n<%(desde)d||n>%(loja)d)return;var L,C;"
            "if(n<=%(ilhas)d){L='🚚 Encomenda até %(continente)d de dezembro para receberes antes do Natal (Açores e Madeira: até %(ilhas)d de dezembro). Levantamento na loja, em Évora, até dia %(loja)d.';C='Encomenda até %(continente)d/12 para chegar antes do Natal (ilhas: até %(ilhas)d/12)'}"
            "else if(n<=%(continente)d){L='🚚 Encomenda até %(continente)d de dezembro para receberes antes do Natal em Portugal Continental. Levantamento na loja, em Évora, até dia %(loja)d.';C='Encomenda até %(continente)d/12 para chegar antes do Natal'}"
            "else{L='🎄 Já não garantimos a entrega antes do Natal, mas podes encomendar online e levantar na loja, em Évora, até dia %(loja)d.';C='Encomenda online e levanta na loja até dia %(loja)d'}"
            "document.querySelectorAll('[data-prazo]').forEach(function(e){e.textContent=e.dataset.prazo==='curto'?C:L;e.hidden=false})})()</script>") % PRAZO_NATAL
PRAZO_HTML = ('<p class="prazo-natal" data-prazo hidden style="background:#fbf3f1;border:1px solid #ecd3ce;border-left:4px solid #b23a2e;'
              'border-radius:8px;padding:.6rem .9rem;margin:0 0 1.4rem;font-size:.92rem"></p>' + JS_PRAZO)


def faixa_prendas(url, lingua="pt"):
    """Faixa do Guia de Prendas no fundo do ecrã (15 nov – 23 dez), que se pode fechar.
    Não aparece nas páginas de prendas nem nas páginas em inglês."""
    h = dt.date.today()
    if lingua != "pt" or "/prendas/" in url or not ((h.month == 12 and h.day <= 23) or (h.month == 11 and h.day >= 15)): return ""
    return ('<div class="fx-prendas" id="fxp" hidden><a href="https://novidades.weatherlightgames.pt/prendas/">'
            '<span class="fxp-i">🎁</span><span class="fxp-t"><strong>Guia de Prendas de Natal</strong><small data-prazo="curto">Ideias por jogo e por preço: cartas, anime, Gundam e TTRPGs</small></span>'
            '<span class="fxp-b">Ver o guia →</span></a><button type="button" aria-label="Fechar" onclick="try{localStorage.setItem(\'wl-fxp\',\'1\')}catch(e){}document.getElementById(\'fxp\').hidden=true">×</button></div>'
            '<style>.fx-prendas{position:fixed;left:50%;bottom:1rem;transform:translateX(-50%);z-index:50;width:min(44rem,calc(100% - 1.5rem));display:flex;align-items:center;'
            'background:#fff;border:1px solid var(--line);border-left:4px solid #b23a2e;border-radius:12px;box-shadow:0 8px 28px rgba(19,35,42,.18);animation:fxp .4s ease-out}'
            '.fx-prendas[hidden]{display:none}.fx-prendas a{flex:1;display:flex;align-items:center;gap:.8rem;padding:.65rem .9rem;text-decoration:none;color:inherit}'
            '.fxp-i{font-size:1.6rem}.fxp-t{display:grid;gap:.1rem;flex:1}.fxp-t strong{font-weight:500}.fxp-t small{color:var(--muted);font-size:.8rem}'
            '.fxp-b{white-space:nowrap;border:1px solid var(--line);border-radius:999px;padding:.3rem .8rem;font-size:.85rem}.fx-prendas a:hover .fxp-b{border-color:#b23a2e}'
            '.fx-prendas button{border:0;background:none;font-size:1.4rem;line-height:1;padding:.4rem .8rem;color:var(--muted);cursor:pointer}'
            '@media(max-width:560px){.fxp-b,.fxp-t small{display:none}}@keyframes fxp{from{opacity:0;transform:translate(-50%,1rem)}}</style>'
            '<script>try{if(!localStorage.getItem("wl-fxp"))setTimeout(function(){document.getElementById("fxp").hidden=false},1500)}catch(e){document.getElementById("fxp").hidden=false}</script>'
            + JS_PRAZO.replace("e.hidden=false", "0"))


def cab_faixa(titulo, sub, crumbs, banner, foco="50% 50%", alt=""):
    """Cabeçalho com faixa de imagem por baixo das nuvens (páginas dos sets e da visita)."""
    return (f'<header class=cf>\n  <div class="wrap">\n    <span class="crumbs">{crumbs}</span>\n'
            f'    <h1>{titulo}</h1>\n    <p class="sub">{sub}</p>\n  </div>\n</header>\n'
            f'<div class="faixa"><img src="{banner}" alt="{html.escape(alt)}" style="object-position:{foco}" fetchpriority="high"></div>')


def cab_pagina(titulo, sub, nome):
    titulo = h1_evora(titulo)
    return (f'<header>\n  <div class="wrap">\n    <span class="crumbs"><a href="/">Novidades Weatherlight</a> › {nome}</span>\n'
            f'    <h1>{titulo}</h1>\n    <p class="sub">{sub}</p>\n  </div>\n</header>')


def escrever(rel, txt):
    f = os.path.join(RAIZ, rel); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "w").write(txt)


def faq(itens):
    return "<dl>" + "".join(f"<dt>{p}</dt><dd>{r}</dd>" for p, r in itens) + "</dl>"


def ancora(chave):
    return re.sub(r"[^a-z]", "", chave.lower())


# ---------------- página: primeira compra ----------------
def primeira_compra(ld_loja):
    url = f"{BASE}/primeira-compra/"
    mapa = ld_loja.get("hasMap", "")
    c = contacto()
    passos = [
        ("Escolhe os produtos", f'Encontras tudo na nossa <a href="{LOJA}/"{NOVA}>loja online</a>: junta ao carrinho o que quiseres. Não encontras o que procuras? Fala connosco: sempre que possível, tentamos encomendá-lo junto dos nossos distribuidores.'),
        ("Escolhe como recebes", "Podes receber em casa, por <strong>DHL</strong> em Portugal Continental ou por <strong>CTT Expresso</strong> nas ilhas, ou escolher <strong>Levantamento em Loja</strong> e vir buscar a tua encomenda a Évora, sem pagar portes. Os portes de envio aparecem no segundo passo do carrinho e dependem do destino, do peso ou valor da encomenda e do método escolhido."),
        ("Paga como preferires", "Aceitamos <strong>cartão de crédito, Multibanco, MB WAY, PayPal, carteira digital e transferência bancária</strong>. Tens um código de desconto? Depois de escolheres o método de pagamento, escreve-o em <strong>Cupão de Desconto</strong>."),
        ("Recebe a confirmação", "Depois de validado o pagamento, recebes um e-mail com a confirmação de que a encomenda está paga e a respetiva fatura."),
        ("Acompanha a entrega", "Quando a encomenda é expedida, recebes um e-mail com o código de tracking. Se escolheste levantar na loja, aparece dentro do nosso horário de funcionamento."),
    ]
    corpo = (
        '<section class="sec"><h2>Como comprar online</h2><ol class="passos">'
        + "".join(f"<li><strong>{a}</strong><p>{b}</p></li>" for a, b in passos) + "</ol></section>\n"
        '<section class="box"><h2>Envios e levantamento</h2><ul class="dates">'
        '<li><span>Portugal Continental</span><span>DHL</span></li>'
        '<li><span>Açores e Madeira</span><span>CTT Expresso</span></li>'
        '<li><span>Levantamento em Loja</span><span>Grátis, na loja em Évora, dentro do horário</span></li></ul>'
        f'<p class="m small">{html.escape(ld_loja.get("address", {}).get("streetAddress", ""))}, Évora · <a href="{mapa}"{NOVA}>Ver no mapa</a> · {TELEFONE}</p></section>\n'
        '<section class="box faq"><h2>Perguntas frequentes</h2>' + faq([
            ("É para oferecer. Chega a tempo?", "Fazemos os possíveis para dar prioridade às encomendas que sabemos que são para oferta, mas não conseguimos garantir uma data se a encomenda for feita com pouca antecedência. Se for para um dia específico, avisa-nos."),
            ("Posso cancelar uma encomenda?", f"Sim, enquanto estiver em processamento: avisa-nos por e-mail ({c}). Se já tiver sido expedida, segue para entrega e podes recusar recebê-la."),
            ("Posso devolver um produto?", f"Sim. Tens 14 dias a partir do dia em que recebes a encomenda para a devolver, sem precisares de indicar o motivo. Os produtos têm de estar nas mesmas condições em que foram entregues: selados, na embalagem original e sem sinais de uso. Pede o formulário de livre resolução ou escreve-nos ({c}). O reembolso, incluindo os portes pagos inicialmente, é feito pelo mesmo método de pagamento. Os detalhes estão na <a href=\"{LOJA}/page/politica-de-devolucao\"{NOVA}>Política de Devolução</a>."),
            ("E se o produto chegar com defeito?", f"Aceitamos trocas quando a encomenda chega com defeito, incompleta, incorreta ou com danos da entrega: escreve-nos ({c}). Se o artigo foi oferecido, a troca é feita com o talão de oferta."),
            ("Não encontro um produto. Conseguem encomendá-lo?", "Sempre que possível, sim. Fala connosco e verificamos a disponibilidade junto dos nossos distribuidores e as alternativas que existem."),
            ("Fazem pré-encomendas de figuras?", "De momento não temos um sistema de pré-encomendas para figuras. Se procuras uma figura específica, fala connosco: analisamos a disponibilidade e se há forma de a encomendar."),
            ("Vendem cartas soltas (Singles) ou compram coleções?", "Não. De momento não vendemos Singles, nem na loja nem online, e não compramos cartas individuais nem coleções."),
            ("Podem ajudar-me a escolher?", "Claro! Seja o teu primeiro TCG, a tua primeira figura ou um presente, ajudamos de acordo com o teu orçamento e os teus gostos. Passa pela loja ou fala connosco."),
            ("Ainda tenho dúvidas. Como vos contacto?", f"Escreve-nos por e-mail ({c}) ou manda-nos uma mensagem no <a href=\"{INSTAGRAM}\"{NOVA}>Instagram</a>."),
        ]) + f'<p class="m small">Lê também a <a href="{LOJA}/page/politica-de-entrega"{NOVA}>Política de Entrega</a>, a <a href="{LOJA}/page/politica-de-devolucao"{NOVA}>Política de Devolução</a> e os <a href="{LOJA}/page/termos-e-condicoes"{NOVA}>Termos e Condições</a>.</p></section>')
    desc = ("Como comprar na Weatherlight, loja de hobby em Évora (Alentejo, Portugal): métodos de pagamento, envios para todo o país "
            "(DHL no Continente, CTT Expresso nas ilhas), levantamento grátis na loja, devoluções e trocas.")
    perguntas = [("Quais são os métodos de pagamento?", "Cartão de crédito, Multibanco, MB WAY, PayPal, carteira digital e transferência bancária."),
                 ("Enviam para todo o país?", "Sim. Para Portugal Continental enviamos por DHL; para os Açores e a Madeira enviamos por CTT Expresso."),
                 ("Posso levantar a encomenda na loja?", "Sim. Escolhe Levantamento em Loja: não pagas portes e levantas na loja em Évora, dentro do horário.")]
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {"@type": "FAQPage", "url": url, "inLanguage": "pt-PT",
          "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in perguntas]}]}
    escrever("primeira-compra/index.html", casca("Primeira compra na Weatherlight | Évora, Alentejo, Portugal", desc, url,
             cab_pagina("Primeira compra na Weatherlight", "Pagamentos, envios, levantamento em Évora e devoluções", "Primeira compra"), corpo, ld))
    return url


# ---------------- página: guia de produtos ----------------
GUIA = [
    ("TCG", "Trading Card Games", [
        ("Booster", "Embalagem selada com cartas de uma coleção. O conteúdo é aleatório e pode trazer cartas comuns, raras e versões especiais."),
        ("Booster Box / Display", "Caixa com vários Boosters da mesma coleção. Boa escolha para quem acompanha cada expansão ou quer mais hipóteses de encontrar cartas especiais."),
        ("Bundle", "Reúne vários Boosters numa só embalagem. A composição varia consoante o jogo e a coleção."),
        ("Starter Deck / Precon", "Deck pré-construído e pronto a jogar: a forma mais simples de começar um TCG sem construir um deck de raiz."),
        ("Promo", "Carta promocional distribuída em produtos especiais, eventos ou campanhas, muitas vezes com arte ou acabamento diferentes."),
    ], "Não precisas de saber jogar para colecionar: muita gente começa pelas ilustrações ou pelas personagens favoritas. E se quiseres jogar, os nossos eventos semanais são o sítio ideal para aprender."),
    ("Acessórios", "Acessórios", [
        ("Sleeves", "Capas que protegem cada carta. A maioria dos TCGs usa <strong>Standard Size</strong>; Yu-Gi-Oh! e outros jogos de cartas mais pequenas usam <strong>Japanese Size</strong>."),
        ("Inner Sleeves e Double Sleeving", "Uma sleeve fina (Perfect Fit) por baixo da sleeve normal, para uma proteção extra."),
        ("Outer Sleeves", "Protegem sleeves ilustradas oficiais, prolongando a sua vida durante o jogo."),
        ("Toploader e Magnetic Case", "Proteções rígidas para guardar e expor cartas mais valiosas. A carta entra primeiro numa sleeve."),
        ("Deckbox, Binder e Playmat", "Para transportar o deck, organizar a coleção em álbum e jogar sobre uma superfície que protege as cartas."),
    ], "Usa sempre sleeves iguais em todo o deck: sleeves diferentes podem tornar algumas cartas identificáveis durante o jogo."),
    ("Figuras", "Figuras de Anime", [
        ("Figuras oficiais", "Todas as figuras da Weatherlight são produtos oficiais, licenciados e de fabricantes autorizados."),
        ("Prize Figure", "Criadas originalmente como prémio nas máquinas japonesas. Ótima relação entre qualidade e preço, ideais para começar uma coleção."),
        ("Scale Figure", "Seguem uma escala definida (1/7, 1/8…), com mais detalhe e acabamentos mais elaborados."),
        ("Statue e figura articulada", "Uma statue é estática, feita para expor; uma figura articulada pode mudar de pose."),
        ("Vêm montadas?", "A maioria chega praticamente pronta a expor. Às vezes basta encaixar a base ou pequenas peças, sem ferramentas nem cola."),
    ], "Não fazemos pré-encomendas de figuras, mas se procuras uma em específico fala connosco: vemos se é possível encomendá-la."),
    ("Model Kits", "Model Kits", [
        ("Gunpla", "Os Model Kits de Gundam (Gundam + Plastic Model)."),
        ("EG, HG, RG e MG", "<strong>EG</strong> (Entry Grade) é ideal para começar; <strong>HG</strong> (High Grade) equilibra simplicidade e detalhe; <strong>RG</strong> (Real Grade) tem mais detalhe e é mais exigente; <strong>MG</strong> (Master Grade) são modelos maiores e mais complexos."),
        ("Snap-Fit", "Na maioria dos kits da Bandai as peças encaixam por pressão: não precisas de cola nem de pintar."),
        ("Ferramentas", "Para começar basta um alicate de corte (Nipper) para separar as peças e uma lima ou esponja abrasiva para as pequenas marcas."),
        ("Action Base", "Base articulada para expor o modelo em poses mais dinâmicas."),
    ], "Alguns kits fazem-se em cerca de uma hora; os mais detalhados podem levar várias sessões."),
    ("Miniaturas", "Miniaturas", [
        ("Gundam Assemble", "Jogo de miniaturas oficial do universo Gundam, da Bandai: cada jogador monta, pinta e comanda as suas unidades em batalhas táticas. Cada miniatura tem cerca de 5 cm."),
        ("Starter Set", "O produto de entrada, com tudo o que precisas para começar a jogar partidas de 3 contra 3."),
        ("Expansion Pack", "Três miniaturas e as respetivas cartas, para alargar a coleção e as opções de jogo."),
        ("Paint Pack", "Três miniaturas, um pincel e tintas, para quem quer começar a pintar."),
        ("Deluxe Set", "Para batalhas de 5 contra 5, com mais miniaturas, cenários com objetivos e unidades maiores, como naves de guerra."),
    ], "As miniaturas vêm por pintar (Unpainted), para as personalizares à tua maneira."),
    ("TTRPGs", "TTRPGs (Jogos Narrativos)", [
        ("TTRPG", "Jogo em que os participantes criam personagens e constroem uma história em conjunto, com regras e, muitas vezes, dados."),
        ("Dice Set", "Conjunto de dados poliédricos: d4, d6, d8, d10, d12 e d20 (o número é o de faces)."),
        ("One-Shot", "Aventura que começa e acaba numa só sessão: a melhor forma de experimentar um sistema novo."),
        ("Ficha de Personagem", "Onde registas as características, capacidades e equipamento da tua personagem."),
    ], "Nunca jogaste? Não precisas de decorar as regras: vê as sessões no calendário de eventos e aparece."),
    ("Blind Boxes", "Blind Boxes", [
        ("Blind Box", "Caixa fechada: só descobres que figura te saiu depois de a abrir. Não dá para escolher e podem sair repetidas."),
        ("Secret / Chase", "Figura mais rara que algumas coleções incluem no lugar de uma das regulares. Nem todas as séries têm."),
        ("Caixa completa (Display)", "Algumas trazem um conjunto das figuras regulares sem repetidos, outras continuam aleatórias. A Secret normalmente não é garantida."),
        ("Mini-Figure", "Refere-se ao tipo e tamanho da figura; Blind Box é a forma como é vendida."),
    ], "Vendemos as Blind Boxes seladas e não as abrimos, pesamos ou tentamos identificar antes da venda: a surpresa é igual para todos."),
    ("Bilhetes", "Bilhetes", [
        ("Bilhetes para eventos", "Alguns eventos especiais, como os Live Plays, têm bilhete à venda na loja online. Os detalhes de cada evento estão no calendário."),
    ], ""),
]


def guia(ld_loja):
    url = f"{BASE}/guia/"
    secs = []
    for chave, titulo, termos, nota in GUIA:
        ic, cor = ESTILO_TIPO.get(chave, ("", "var(--sea-2)"))
        extra = f'<p class="m small">{nota}</p>' if nota else ""
        curto = titulo.split(" (")[0]
        link = (f'<p class="ver"><a class="insc" href="{EVENTOS}/"{NOVA}>📅 Ver o calendário de eventos <span>↗</span></a></p>' if chave in ("Bilhetes", "TTRPGs")
                else f'<p class="ver"><a class="insc" href="{("/" + CATEGORIAS[chave]["slug"] + "/") if chave in CATEGORIAS else ("/#" + html.escape(chave))}">Ver as novidades de {curto} →</a></p>')
        secs.append(f'<section class="box faq guia" id="{ancora(chave)}"><h2><span class="ic" aria-hidden="true">{ic}</span>'
                    f'<span style="color:{cor}">{titulo}</span></h2>{faq(termos)}{extra}{link}</section>')
    indice = ('<nav class="help" aria-label="Categorias">' + "".join(
        f'<a href="#{ancora(c)}"><strong>{ESTILO_TIPO.get(c, ("",))[0]} {t.split(" (")[0]}</strong><span>{", ".join(x[0] for x in termos[:3])}</span></a>'
        for c, t, termos, _ in GUIA) + "</nav>")
    corpo = (indice + "\n" + "\n".join(secs) +
             f'\n<p class="m small">Falta algum termo? Vê o <a href="{GL}"{NOVA}>Glossário</a> ou a <a href="{CA}"{NOVA}>Central de Ajuda</a>, ou pergunta-nos na loja.</p>')
    desc = ("Guia de produtos da Weatherlight, em Évora (Alentejo, Portugal): Boosters e Displays, sleeves, Prize e Scale Figures, "
            "Gunpla HG, RG e MG, Gundam Assemble, TTRPGs e Blind Boxes explicados de forma simples.")
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {"@type": "WebPage", "name": "Guia de produtos — Weatherlight", "url": url,
          "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]}}]}
    escrever("guia/index.html", casca("Guia de produtos: o que estou a comprar? | Weatherlight, Évora", desc, url,
             cab_pagina("O que estou a comprar?", "Os produtos da Weatherlight explicados por categoria", "Guia de produtos"), corpo, ld))
    return url



# ---------------- peças comuns (cartões, filtros, dias) ----------------
UTM = "utm_source=novidades&utm_medium=site&utm_campaign=novidades"
try: COLECCOES = json.load(open(os.path.join(AQUI, "coleccoes.json")))
except (FileNotFoundError, ValueError): COLECCOES = []
# Página do jogo no calendário de eventos, a partir do nome do produto
JOGOS = [(r"one piece", "One Piece", "one-piece"), (r"pok[eé]mon", "Pokémon", "pokemon"), (r"magic", "Magic", "magic"),
         (r"yu-?gi-?oh", "Yu-Gi-Oh!", "yu-gi-oh"), (r"riftbound", "Riftbound", "riftbound"), (r"digimon", "Digimon", "digimon"),
         (r"gundam assemble", "Gundam Assemble", "gundam-assemble"), (r"gundam card game", "Gundam", "gundam"),
         (r"cyberpunk", "Cyberpunk", "cyberpunk")]
TIPO_EN = {"TCG": "TCG", "Acessórios": "Accessories", "Figuras": "Figures", "Model Kits": "Model Kits", "Miniaturas": "Miniatures",
           "TTRPGs": "TTRPGs", "Blind Boxes": "Blind Boxes", "Peluches": "Plushies", "Bilhetes": "Tickets", "Outros": "Other"}
DIA_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MES_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def loja_url(u, fonte=UTM):
    """Link para a loja com a marca de origem (para a Shopkit mostrar as visitas que vêm daqui)."""
    return u + ("&" if "?" in u else "?") + fonte


def coleccao(d):
    """Set do produto (bot/coleccoes.json): link para a lista de cartas que podem sair."""
    nome = d["nome"]
    for c in COLECCOES:  # primeiro os sets indicados um a um, depois as regras automáticas por jogo
        if c.get("auto") or c["jogo"].lower() not in nome.lower(): continue
        if re.search(c["rx"], nome, re.I): return c
    for c in COLECCOES:
        if not c.get("auto") or c["jogo"].lower() not in nome.lower(): continue
        m = re.search(c["rx"], nome, re.I)
        if m:
            p, n = m.group(1), int(m.group(2))
            return {"codigo": c["formato"].format(P=p.upper(), n=n), "url": c["url"].format(p=p.lower(), n=n), "fonte": c.get("fonte", "")}
    return None


def jogo(d):
    if d["tipo"] not in ("TCG", "Miniaturas"): return None
    n = d["nome"].lower()
    for rx, nome, pasta in JOGOS:
        if re.search(rx, n): return nome, f"{EVENTOS}/{pasta}/"
    return None


def card(d, en=False):
    fs = fotos(d); alt = html.escape(d["nome"]); u = html.escape(loja_url(d["url"]))
    img = "".join(f'<img src="{html.escape(quadrado(x))}" alt="{alt if i == 0 else ""}" loading="lazy"{" class=on" if i == 0 else ""}>'
                  for i, x in enumerate(fs)) or '<i></i>'
    if len(fs) > 1: img += '<b class="dots">' + "<u></u>" * len(fs) + "</b>"
    cor = ESTILO_TIPO.get(d["tipo"], ("", "var(--muted)"))[1]
    j = jogo(d)
    col = coleccao(d) if d["tipo"] == "TCG" else None
    cartas = (f'<a class="evl cl" href="{html.escape(col["url"])}"{NOVA}>🃏 ' + (f'{html.escape(col["codigo"])} card list ↗' if en else f'Ver as cartas de {html.escape(col["codigo"])} ↗') + '</a>') if col else ""
    ev = ""
    if j: ev = f'<a class="evl" href="{j[1]}"{NOVA}>📅 ' + (f'{html.escape(j[0])} events' if en else f'Eventos de {html.escape(j[0])}') + '</a>'
    return (f'<article class="np" data-t="{html.escape(d["tipo"])}">'
            f'<a class="phl" href="{u}"{NOVA} tabindex="-1" aria-hidden="true"><span class="ph{" sl" if len(fs) > 1 else ""}">{img}</span></a>'
            + (f'<span class="tg"><a class="chip" href="/{CATEGORIAS[d["tipo"]]["slug"]}/" style="color:{cor}">{html.escape(d["tipo"])}</a></span>' if (not en and d["tipo"] in CATEGORIAS)
               else f'<span class="tg"><span class="chip" style="color:{cor}">{html.escape(TIPO_EN.get(d["tipo"], d["tipo"]) if en else d["tipo"])}</span></span>') +
            f'<a class="nm" href="{u}"{NOVA}><strong>{alt}</strong></a>'
            f'<span class="price">{preco(d.get("preco"))}</span>{ev}{cartas}</article>')


def filtros_html(lista, en=False):
    presentes = [t for t in ORDEM if any(d["tipo"] == t for d in lista)]
    t1, t2, todos = (("Filter by category", "you can pick several", "All") if en
                     else ("Filtra por categoria", "podes escolher várias", "Todas"))
    return (f'<div class="flt"><p class="flt-t">{t1} <span>· {t2}</span></p>'
            f'<div class="filters" role="group" aria-label="{t1} ({t2})">'
            f'<button type="button" class="f f-all" data-t="all" aria-pressed="true"><img src="/logos/wl.webp" alt="" width="139" height="160">{todos}</button>'
            + "".join(f'<button type="button" class="f" data-t="{html.escape(t)}" aria-pressed="false" style="--gc:{ESTILO_TIPO[t][1]}">'
                      f'<span class="ic" aria-hidden="true">{ESTILO_TIPO[t][0]}</span>{html.escape(TIPO_EN.get(t, t) if en else t)}</button>' for t in presentes)
            + '</div></div>')


def dias_html(lista, en=False):
    grupos, ordem = {}, []
    for d in lista:
        k = lisboa(d["data"]).date()
        if k not in grupos: grupos[k] = []; ordem.append(k)
        grupos[k].append(d)

    def titulo(k):
        if en: return f'<span>{DIA_EN[k.weekday()]}</span> <small>{MES_EN[k.month - 1]} {k.day}</small>'
        return f'<span>{SEM[k.weekday()].capitalize()}</span> <small>{k.day} de {MES[k.month - 1]}</small>'
    return "".join(f'<section class="dia"><h2>{titulo(k)}</h2><div class="grid">{"".join(card(d, en) for d in grupos[k])}</div></section>'
                   for k in ordem)


def produto_ld(d, ld_loja):
    x = {"@type": "Product", "name": d["nome"], "url": d["url"], "image": fotos(d)[:3] or None,
         "brand": {"@type": "Brand", "name": d["marca"]} if d.get("marca") else None, "gtin13": d.get("gtin") or None,
         "offers": {"@type": "Offer", "price": d.get("preco"), "priceCurrency": "EUR", "url": d["url"],
                    "seller": {"@id": ld_loja["@id"]}} if d.get("preco") is not None else None}
    return {k: v for k, v in x.items() if v}


# ---------------- arquivo por mês ----------------
def arquivo(dados, ld_loja):
    meses = {}
    for d in dados:
        k = lisboa(d["data"]).strftime("%Y-%m")
        meses.setdefault(k, []).append(d)
    urls, linhas = [], []
    for k in sorted(meses, reverse=True):
        ano, m = int(k[:4]), int(k[5:])
        nome = f"{MES[m - 1].capitalize()} de {ano}"
        lista = meses[k]
        url = f"{BASE}/arquivo/{k}/"
        tipos = [t for t in ORDEM if any(d["tipo"] == t for d in lista)]
        corpo = (filtros_html(lista) + "\n" + dias_html(lista) +
                 f'\n<p class="ver"><a class="insc" href="/arquivo/">← Todos os meses</a></p>')
        ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
            "@type": "CollectionPage", "name": f"Novidades Weatherlight — {nome}", "url": url, "inLanguage": "pt-PT",
            "about": {"@id": ld_loja["@id"]},
            "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": produto_ld(d, ld_loja)}
                                                                    for i, d in enumerate(lista[:100])]}}]}
        desc = (f"Os produtos que chegaram à Weatherlight, em Évora (Alentejo, Portugal), em {nome.lower()}: "
                + ", ".join(tipos) + ".")
        escrever(f"arquivo/{k}/index.html", casca(f"Novidades de {nome} | Weatherlight, Évora", desc, url,
                 cab_pagina(f"Novidades de {nome}", f"{len(lista)} produtos chegaram à Weatherlight este mês", f'<a href="/arquivo/">Arquivo</a> › {nome}'),
                 corpo, ld, js=JS_FOTOS + JS_FILTROS))
        urls.append(url)
        linhas.append(f'<a href="/arquivo/{k}/"><strong>{nome}</strong><span>{len(lista)} produtos · {", ".join(tipos[:4])}</span></a>')
    url = f"{BASE}/arquivo/"
    corpo = (f'<nav class="help" aria-label="Meses">{"".join(linhas)}</nav>' if linhas
             else '<section class="box"><p class="m">Ainda não há meses no arquivo.</p></section>')
    escrever("arquivo/index.html", casca("Arquivo de novidades | Weatherlight, Évora", "Todas as novidades da Weatherlight, em Évora, mês a mês.", url,
             cab_pagina("Arquivo de novidades", "Tudo o que chegou à Weatherlight, mês a mês", "Arquivo"), corpo,
             {"@context": "https://schema.org", "@graph": [ld_loja]}))
    return [url] + urls


# ---------------- versão em inglês ----------------
def ingles(vis, ld_loja):
    url = f"{BASE}/en/"
    end = ld_loja.get("address", {})
    mapa = ld_loja.get("hasMap", "")
    cab = (f'<header class="home">\n  <div class="wrap">\n    <span class="eyebrow">Updated every hour · Évora, Portugal</span>\n'
           f'    <h1>Weatherlight <em>New Arrivals</em></h1>\n'
           f'    <p class="sub">The latest products at Weatherlight, your hobby shop in Évora, Alentejo</p>\n'
           f'    <p class="lede">Trading Card Games, accessories, anime figures, Model Kits, miniatures, TTRPGs, blind boxes and plushies: everything that arrives at Weatherlight shows up here on the same day. Find it in our <a href="{loja_url(LOJA + "/")}"{NOVA}>online shop</a> or at the shop in Évora.</p>\n'
           f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span>'
           f'<a href="{mapa}"{NOVA}>📍 Map</a><a href="{INSTAGRAM}"{NOVA}>Instagram</a><a href="{EVENTOS}/en/"{NOVA}>📅 Events (English)</a><a href="{EVENTOS}/en/"{NOVA}>🧭 Visiting Évora?</a>'
           f'<a href="/" hreflang="pt" lang="pt">🇵🇹 Português</a></div>\n  </div>\n</header>')
    visita = ('<section class="box"><h2>Visiting from abroad?</h2><ul class="dates">'
              '<li><span>Shop</span><span>Come in and browse, or ask us about anything you saw online</span></li>'
              '<li><span>Pick-up in store</span><span>Order online and choose “Levantamento em Loja” to collect it for free</span></li>'
              '<li><span>Payment</span><span>Credit card, Multibanco, MB WAY, PayPal, digital wallet or bank transfer</span></li>'
              '<li><span>Shipping</span><span>Within Portugal: DHL to the mainland, CTT Expresso to the Azores and Madeira</span></li>'
              '<li><span>Language</span><span>We all speak English, so just ask!</span></li></ul>'
              f'<p class="m small">{html.escape(end.get("streetAddress", ""))}, Évora · <a href="{mapa}"{NOVA}>Open in Maps</a> · Questions: {contacto()}</p></section>')
    corpo = (f"    {filtros_html(vis, True)}\n    {dias_html(vis, True) or '<section class=box><p class=m>New products show up here as soon as they arrive.</p></section>'}\n    {visita}\n"
             f'    <p class="ver"><a class="insc" href="/arquivo/">📦 Older arrivals (Portuguese archive) →</a></p>')
    desc = ("New arrivals at Weatherlight, a hobby shop in Évora (Alentejo, Portugal): trading card games, anime figures, Gunpla, "
            "miniatures, blind boxes and more. Updated every hour.")
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": "Weatherlight New Arrivals — Évora, Portugal", "url": url, "inLanguage": "en",
        "about": {"@id": ld_loja["@id"]},
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": produto_ld(d, ld_loja)}
                                                                for i, d in enumerate(vis[:50])]}}]}
    og = next((quadrado(fotos(d)[0]) for d in vis if fotos(d)), "")
    escrever("en/index.html", casca("Weatherlight New Arrivals | Évora, Portugal", desc, url, cab, corpo, ld, og, JS_FOTOS + JS_FILTROS,
                                    lingua="en", alt={"pt": f"{BASE}/", "en": url}))
    return url




# ---------------- páginas por categoria ----------------
CATEGORIAS = {
    "TCG": {
        "slug": "tcg", "h1": "Trading Card Games em Évora", "nome": "Trading Card Games",
        "sub": "Boosters, Booster Boxes, Starter Decks e muito mais, na Weatherlight, em Évora",
        "intro": "Na Weatherlight encontras alguns dos principais Trading Card Games da atualidade: Pokémon TCG, Magic: The Gathering, "
                 "One Piece Card Game, Gundam Card Game, Disney Lorcana, Yu-Gi-Oh!, Digimon Card Game, Star Wars: Unlimited, Riftbound, "
                 "Weiß Schwarz, hololive, Cyberpunk TCG e Dragon Ball Super Card Game Fusion World. Aqui ficam todas as novidades que chegam à loja, em Évora.",
        "faq": [
            ("Qual é o melhor Trading Card Game para começar?", "Não existe uma resposta única, depende dos teus interesses. Pokémon TCG tem regras simples e uma comunidade muito ativa; Magic: The Gathering oferece uma enorme profundidade estratégica; One Piece Card Game é ideal para os fãs do universo de Eiichiro Oda. Se ainda tens dúvidas, ajudamos-te a encontrar o jogo certo."),
            ("Preciso de saber jogar para começar a colecionar?", "Não. Muitas pessoas começam pelas cartas das personagens favoritas, pelas ilustrações ou pelo prazer de completar uma coleção. Aprender a jogar pode vir depois, ao teu ritmo."),
            ("Qual é a diferença entre um Booster e uma Booster Box?", "Um Booster tem um único conjunto de cartas; uma Booster Box reúne vários Boosters da mesma coleção. Para experimentar uma coleção, um Booster chega; para acompanhar cada expansão, a Booster Box é mais completa."),
            ("Posso participar num torneio sendo iniciante?", "Claro. Muitos eventos são pensados para receber novos jogadores, como os pré-lançamentos e os encontros semanais, onde o objetivo é jogar, aprender e divertir-te. Vê o calendário de eventos."),
            ("A Weatherlight vende cartas soltas (Singles)?", "Não. De momento não vendemos Singles, nem na loja nem online."),
        ],
        "eventos": True,
    },
    "Figuras": {
        "slug": "figuras", "h1": "Figuras de anime em Évora", "nome": "Figuras de Anime",
        "sub": "Prize Figures, Scale Figures, Nendoroid e muito mais, na Weatherlight, em Évora",
        "intro": "Figuras oficiais de anime, videojogos e séries, de marcas e linhas reconhecidas internacionalmente, para quem procura a primeira "
                 "figura ou peças mais detalhadas para a coleção. Aqui ficam todas as figuras que chegam à Weatherlight, em Évora.",
        "faq": [
            ("As figuras são oficiais?", "Sim. Todas as figuras da Weatherlight são produtos oficiais, licenciados pelos detentores das marcas e produzidos por fabricantes autorizados."),
            ("Qual é a diferença entre uma Prize Figure e uma Scale Figure?", "As Prize Figures oferecem uma excelente relação entre qualidade e preço, ótimas para começar uma coleção. As Scale Figures têm normalmente mais detalhe, acabamentos mais elaborados e uma escala definida em relação à personagem."),
            ("As figuras vêm montadas?", "A maioria chega praticamente pronta a expor. Às vezes basta encaixar a base ou pequenas peças, sem ferramentas nem cola."),
            ("Fazem pré-encomendas de figuras?", "De momento não temos um sistema de pré-encomendas para figuras. Se procuras uma figura específica, fala connosco: analisamos a disponibilidade e se há forma de a encomendar."),
            ("Podem ajudar-me a escolher uma figura?", "Claro! Aconselhamos-te de acordo com o teu orçamento, a tua série favorita ou o tipo de figura que procuras."),
        ],
    },
    "Model Kits": {
        "slug": "model-kits", "h1": "Model Kits e Gunpla em Évora", "nome": "Model Kits",
        "sub": "Gunpla, Model Kits de One Piece e acessórios, na Weatherlight, em Évora",
        "intro": "Na Weatherlight encontras Model Kits para todos os níveis: Gunpla, inspirados no universo Mobile Suit Gundam, e os Model Kits "
                 "de One Piece, dedicados aos navios da série. Aqui ficam todos os Model Kits que chegam à loja, em Évora.",
        "faq": [
            ("Preciso de experiência para começar?", "Não. Há Model Kits pensados para iniciantes, com instruções claras e montagem simples. Linhas como Entry Grade (EG) e High Grade (HG) são as mais indicadas para o primeiro kit."),
            ("É preciso cola ou pintar?", "Na maioria dos Model Kits da Bandai, não: as peças encaixam por pressão (snap-fit) e já vêm em plástico colorido. A pintura é opcional, para quem quer personalizar."),
            ("Que ferramentas preciso?", "Para a maioria dos kits basta um alicate de corte para separar as peças e uma lima ou esponja abrasiva para as pequenas marcas."),
            ("Como escolho o meu primeiro Model Kit?", "Escolhe um modelo de que gostes visualmente e que pertença a uma linha para iniciantes. Se tiveres dúvidas, ajudamos-te a escolher."),
            ("A Weatherlight organiza encontros de Model Kits?", "Sim! Organizamos regularmente encontros para construir, conversar e conhecer outros fãs, abertos a todos. Anunciamos as datas no Instagram."),
        ],
    },
}


def categoria(chave, dados, ld_loja):
    c = CATEGORIAS[chave]
    url = f"{BASE}/{c['slug']}/"
    lista = [d for d in dados if d["tipo"] == chave]
    ic, cor = ESTILO_TIPO.get(chave, ("", "var(--sea-2)"))
    g = next((x for x in GUIA if x[0] == chave), None)
    guia_box = (f'<section class="box faq guia"><h2><span class="ic" aria-hidden="true">{ic}</span><span style="color:{cor}">O que estou a comprar?</span></h2>'
                f'{faq(g[2])}<p class="ver"><a class="insc" href="/guia/#{ancora(chave)}">Ver o guia completo →</a></p></section>') if g else ""
    jogos = ""
    if c.get("eventos"):
        jogos = ('<section class="sec"><h2>Jogar na Weatherlight</h2><nav class="help" aria-label="Eventos por jogo">' + "".join(
            f'<a href="{EVENTOS}/{pasta}/"{NOVA}><strong>{nome}</strong><span>Eventos semanais e especiais</span></a>'
            for _, nome, pasta in JOGOS if pasta != "gundam-assemble") + "</nav></section>")
    anime = ""
    if chave in ("Figuras", "Model Kits", "Blind Boxes", "Peluches"):
        extra = (' Para Gunpla, vê o <a href="https://gundam.weatherlightgames.pt/"' + NOVA + '>Gundam em Évora</a>, com os kits por grau e por série e o guia do primeiro Gunpla.') if chave == "Model Kits" else ""
        anime = ('<section class="box sabias"><h2>Procuras algo do teu anime favorito?</h2><p class="m">No <a href="https://anime.weatherlightgames.pt/"' + NOVA
                 + '>Anime em Évora</a> tens tudo o que está disponível agora, organizado por anime: One Piece, Frieren, Jujutsu Kaisen, Hatsune Miku e muitos mais.'
                 + extra + '</p><p class="lks2"><a class="insc" href="https://anime.weatherlightgames.pt/"' + NOVA + '>🌸 Escolhe o teu anime</a></p></section>\n')
    lanc = sets_cartoes(dados) if chave == "TCG" else ""
    if lanc: lanc = f'<section class="sec lanc"><h2>Últimos lançamentos</h2>{lanc}</section>\n'
    ant = sets_cartoes(dados, True) if chave == "TCG" else ""
    if ant: ant = f'<section class="sec lanc"><h2>Lançamentos anteriores</h2>{ant}</section>\n'
    corpo = (f'<p class="intro-cat">{c["intro"]}</p>\n' + lanc
             + (dias_html(lista) or '<section class="box"><p class="m">As novidades desta categoria aparecem aqui assim que chegam à loja.</p></section>')
             + f"\n{ant}{anime}{guia_box}\n<section class=\"box faq\"><h2>Perguntas frequentes</h2>{faq(c['faq'])}</section>\n{jogos}\n"
             f'<p class="ver"><a class="insc" href="/">← Todas as novidades</a></p>')
    desc = f"{c['h1']}: as novidades de {c['nome']} na Weatherlight, loja de hobby em Évora (Alentejo, Portugal), com guia e perguntas frequentes."
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": f"{c['h1']} — Weatherlight", "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
        "spatialCoverage": {"@type": "Place", "name": "Évora, Alentejo, Portugal"},
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": produto_ld(d, ld_loja)}
                                                                for i, d in enumerate(lista[:100])]}},
        {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r)}}
                                                       for p, r in c["faq"]]}]}
    og = next((quadrado(fotos(d)[0]) for d in lista if fotos(d)), "")
    escrever(f"{c['slug']}/index.html", casca(f"{c['h1']} | Novidades Weatherlight, Alentejo", desc, url,
             cab_pagina(c["h1"], c["sub"], c["nome"]), corpo, ld, og, JS_FOTOS))
    return url



# ---------------- página: vens de fora de Évora? ----------------
TERRAS = ["Montemor-o-Novo", "Vendas Novas", "Arraiolos", "Mora", "Estremoz", "Borba", "Redondo", "Vila Viçosa",
          "Reguengos de Monsaraz", "Mourão", "Portel", "Viana do Alentejo", "Alvito", "Beja"]


FOTOS_LOJA = [  # pela ordem da grelha: alta, larga, alta, depois larguras em pares
    ("5.webp", "Prateleiras de boosters, displays e peluches de Pokémon", 787, 1400),
    ("7.webp", "Fachada da Weatherlight Games em Évora, com as montras de Card Games, Board Games, Game Supplies e Collectibles", 1600, 900),
    ("6.webp", "Estante de produtos selados de vários jogos de cartas", 787, 1400),
    ("8.webp", "Zona de jogo com mesas e cadeiras para torneios, ao lado das estantes de figuras de anime", 1600, 900),
    ("10.webp", "Sala de jogo vista do fundo, com o balcão, figuras, Funko Pop e a vitrine de miniaturas", 1600, 900),
    ("9.webp", "Estantes de figuras de anime, Funko Pop e peluches de One Piece e Pokémon", 1600, 900),
    ("13.webp", "Vista do balcão para as mesas de jogo e as estantes de acessórios e Magic: The Gathering", 1600, 900),
    ("11.webp", "Parede de dados, deck boxes, playmats e mystery bags junto à montra", 1600, 900),
    ("12.webp", "Sleeves Ultimate Guard, deck boxes, produtos selados e o balcão da loja", 1600, 900),
    ("1.webp", "Mesas de jogo e prateleiras de Trading Card Games, figuras e peluches", 1400, 788),
]
CSS_GALERIA = (".galeria-loja{display:grid;grid-template-columns:repeat(4,1fr);grid-auto-flow:dense;gap:.6rem;margin-top:.8rem}"
               ".galeria-loja img{width:100%;height:100%;object-fit:cover;border-radius:10px;display:block;aspect-ratio:16/9}"
               ".galeria-loja .alta{grid-row:span 2}.galeria-loja .alta img{aspect-ratio:auto}"
               ".galeria-loja .larga{grid-column:span 2}"
               "@media(max-width:700px){.galeria-loja{grid-template-columns:1fr 1fr}.galeria-loja .larga{grid-column:span 2}.galeria-loja .alta{grid-row:auto}.galeria-loja .alta img{aspect-ratio:9/16}}")


def galeria_loja():
    fig = "".join(f'<a class="{"alta" if h > w else "larga"}" href="/img/loja/{f}"{NOVA}><img src="/img/loja/{f}" alt="{a}" width="{w}" height="{h}" loading="lazy" decoding="async"></a>'
                  for f, a, w, h in FOTOS_LOJA)
    return (f'<section class="box"><style>{CSS_GALERIA}</style><h2>Conhece a loja</h2>'
            f'<p>Mais de uma dezena de jogos de cartas, figuras, Model Kits e acessórios, com mesas para jogar todas as semanas. É isto que te espera em Évora.</p>'
            f'<div class="galeria-loja">{fig}</div>'
            f'<p class="m small" style="margin-top:.8rem">Queres ver a loja cheia, num dia de torneio? Segue os recaps semanais no '
            f'<a href="https://www.instagram.com/weatherlightgames/"{NOVA}>Instagram</a> e espreita as fotos dos eventos no <a href="{EVENTOS}/arquivo/"{NOVA}>arquivo do calendário</a>.</p></section>')



def de_fora(ld_loja):
    url = f"{BASE}/vens-de-fora/"
    end = ld_loja.get("address", {}); mapa = ld_loja.get("hasMap", "")
    lista = ", ".join(TERRAS[:-1]) + " ou " + TERRAS[-1]
    cartoes = (f'<nav class="help" aria-label="Planear a visita">'
               f'<a href="{EVENTOS}/"{NOVA}><strong>📅 Calendário de eventos</strong><span>Torneios semanais, pré-lançamentos e Release Events: escolhe o dia e planeia a viagem</span></a>'
               f'<a href="{EVENTOS}/primeira-vez/"{NOVA}><strong>🎲 Primeira vez num evento?</strong><span>O que precisas de saber antes de vir jogar connosco</span></a>'
               f'<a href="/tcg/"><strong>🃏 Últimos lançamentos</strong><span>Os sets mais recentes de cada jogo que tens à tua espera em Évora</span></a>'
               f'<a href="{loja_url(LOJA + "/")}"{NOVA}><strong>🛒 Não podes vir?</strong><span>Encomenda online e recebe em casa, ou levanta na loja quando vieres</span></a></nav>')
    perguntas = [
        (f"Há uma loja de Trading Card Games perto de {TERRAS[0]}, {TERRAS[1]} ou {TERRAS[4]}?",
         "Sim: a Weatherlight Games &amp; Collectibles, em Évora, a cerca de uma hora de carro, ou menos, das terras do Alentejo central. Temos Pokémon TCG, Magic: The Gathering, One Piece Card Game, "
         "Yu-Gi-Oh!, Digimon, Gundam Card Game, Riftbound e muitos outros jogos, além de figuras de anime, Model Kits e miniaturas."),
        ("Posso participar nos eventos mesmo vivendo fora de Évora?",
         f"Claro! Muitos dos nossos jogadores vêm de fora. Vê as datas e as inscrições de cada evento no <a href=\"{EVENTOS}/\"{NOVA}>calendário</a>; para os torneios, chega um pouco antes para o check-in."),
        ("Posso encomendar online e levantar na loja?",
         "Sim. Na loja online escolhe Levantamento em Loja: não pagas portes e levantas a encomenda em Évora, dentro do horário. Dá jeito para juntar a compra a um dia de evento."),
        ("Enviam para a minha terra?",
         "Sim, enviamos para todo o país: por DHL em Portugal Continental e por CTT Expresso nos Açores e na Madeira. Vê a página da <a href=\"/primeira-compra/\">primeira compra</a>."),
        ("Onde fica a loja?",
         f"Na {html.escape(end.get('streetAddress', ''))}, {html.escape(end.get('postalCode', ''))} Évora. <a href=\"{mapa}\"{NOVA}>Abre no Google Maps</a> para veres o caminho."),
    ]
    corpo = (f'<p class="intro-cat">Vens de {lista}? A Weatherlight é a tua loja de hobby no Alentejo: Trading Card Games, figuras de anime, '
             f'Model Kits, miniaturas e eventos todas as semanas, em Évora. Vale a viagem, e nós ajudamos-te a planeá-la.</p>\n{cartoes}\n'
             f'<section class="box"><h2>Planeia a visita</h2><ul class="dates">'
             f'<li><span>Morada</span><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span></li>'
             f'<li><span>Telefone</span><span>{TELEFONE}</span></li>'
             f'<li><span>Mapa</span><span><a href="{mapa}"{NOVA}>Abrir no Google Maps</a></span></li></ul>'
             f'{ler("horario.html", HORARIO_PADRAO).strip().replace("close hor", "m small")}</section>\n'
             f'{galeria_loja()}\n'
             f'<section class="box faq"><h2>Perguntas frequentes</h2>{faq(perguntas)}</section>\n'
             f'<p class="ver"><a class="insc" href="/">← Todas as novidades</a></p>')
    desc = (f"Vens de {lista}? A Weatherlight, em Évora, é a tua loja de hobby no Alentejo: Trading Card Games, figuras, Model Kits e eventos semanais. "
            "Horário, morada, eventos e encomendas com levantamento na loja.")
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "WebPage", "name": "Vens de fora de Évora? — Weatherlight", "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
        "spatialCoverage": [{"@type": "Place", "name": f"{t}, Alentejo, Portugal"} for t in ["Évora"] + TERRAS]},
        {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r).replace("&amp;", "&")}}
                                                       for p, r in perguntas]}]}
    escrever("vens-de-fora/index.html", casca("Vens de fora de Évora? | Weatherlight, loja de hobby no Alentejo", desc, url,
             cab_faixa("Vens de fora de <em>Évora</em>?", "Eventos, novidades e levantamento na loja, na Weatherlight, em Évora",
                       '<a href="/">Novidades Weatherlight</a> › Vens de fora de Évora?', "/img/fachada-loja.webp", "50% 52%",
                       "A frente da loja Weatherlight Games, na Rua Frei José Maria Évora, em Évora"), corpo, ld, BASE + "/img/fachada-loja.webp",
             alt={"pt": url, "en": f"{EVENTOS}/en/"}))
    return url

# ---------------- página: visiting Évora? (inglês) ----------------
def visita_en(ld_loja):
    """A página para quem visita Évora (em inglês) passou para o calendário: eventos.weatherlightgames.pt/en/.
    Fica aqui só um reencaminhamento, para os links antigos continuarem a funcionar (não entra no sitemap)."""
    destino = f"{EVENTOS}/en/"
    escrever("en/visit/index.html", f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Visiting Évora? | Weatherlight</title>
<link rel="canonical" href="{destino}"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url={destino}"></head>
<body><p>This page moved to <a href="{destino}">{destino}</a>.</p></body></html>
''')
    return None


# ---------------- páginas dos sets (últimos lançamentos de cada jogo) ----------------
try: SETS = json.load(open(os.path.join(AQUI, "sets.json")))
except (FileNotFoundError, ValueError): SETS = []
CSS_SETS = (".sabias{border-left:3px solid var(--brass)}.sabias h2{margin-bottom:.4rem}.faixa{position:relative;z-index:0;height:calc(clamp(150px,24vw,320px) + 120px);margin-top:-120px;overflow:hidden;background:#13232a}"
            "header.cf{z-index:2;-webkit-mask-image:linear-gradient(to bottom,#000 calc(100% - 120px),transparent);mask-image:linear-gradient(to bottom,#000 calc(100% - 120px),transparent)}"
            "header.cf::after{display:none}header.cf .wrap{padding-bottom:8.5rem}"
            ".faixa img{display:block;width:100%;height:100%;object-fit:cover}"
            ".sets{display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:.8rem}"
            ".setc{display:grid;background:var(--paper);border:1px solid var(--line);border-radius:8px;overflow:hidden;text-decoration:none;color:inherit}"
            ".setc:hover{border-color:var(--sea-2)}"
            ".setc .fx2{height:7.5rem;background:#13232a center/cover no-repeat}"
            ".setc .fx2.sem{display:grid;place-items:center;color:#d6e5e8;font-weight:600;letter-spacing:.06em}"
            ".setc span.t2{padding:.7rem .9rem;display:grid;gap:.15rem}.setc small{color:var(--muted);font-size:.8rem}"
            ".lanc.topo .sets{grid-auto-flow:column;grid-auto-columns:minmax(10rem,11.5rem);gap:.6rem;grid-template-columns:none;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:.4rem}"
            ".lanc.topo .setc{scroll-snap-align:start}.lanc.topo .setc .fx2{height:3.6rem}.lanc.topo .t2{padding:.45rem .65rem}"
            ".lanc.topo .t2 strong{font-size:.82rem;font-weight:500;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.lanc.topo .t2 small{display:none}"
            ".lanc.topo h2{font-size:1rem;margin-bottom:.5rem}.lanc.topo{margin-bottom:1.2rem}.lanc h2 small{font-size:.75rem;color:var(--muted);text-transform:none;letter-spacing:0}"
            ".setc{position:relative}.breve{position:absolute;top:.45rem;left:.45rem;font-size:.7rem;font-weight:400;font-style:normal;line-height:1;letter-spacing:.02em;background:rgba(255,255,255,.88);color:var(--ink);padding:.28rem .45rem;border-radius:4px}"
            ".lanc.topo .breve{top:.3rem;left:.3rem;font-size:.6rem;padding:.22rem .35rem}"
            ".lks2{display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0 1.8rem}.lanc{margin:0 0 1.6rem}")
CSS += CSS_SETS


try: SETS_PRODUTOS = json.load(open(os.path.join(AQUI, "sets_produtos.json")))
except (FileNotFoundError, ValueError): SETS_PRODUTOS = []


def set_lista(s, dados):
    vistos, out = set(), []
    for d in list(dados) + SETS_PRODUTOS:
        if d["url"] in vistos or not d.get("nome"): continue
        d.setdefault("tipo", tipo(d["nome"]))
        if d["tipo"] == "TCG" and re.search(s["rx"], d["nome"], re.I): vistos.add(d["url"]); out.append(d)
    return out


def set_nome(s):
    return s.get("titulo") or f"{s['codigo']} {s['nome']}"


def set_cartas(s):
    if s.get("cartas"): return {"url": s["cartas"], "fonte": s.get("fonte_cartas", "")}
    return next((c for c in COLECCOES if c.get("codigo", "").lower() == s["codigo"].lower()), None)


def set_futuro(s):
    return s.get("lancamento", "") > dt.date.today().isoformat()


def set_anterior(s):
    """Um set passa a 'anterior' quando sai outro set do mesmo jogo (os que ainda vão sair não contam)."""
    return any(o is not s and o["jogo"] == s["jogo"] and not set_futuro(o) and o.get("lancamento", "") > s.get("lancamento", "") for o in SETS)


def data_curta(iso):
    k = dt.date.fromisoformat(iso); return f"{k.day} {MES[k.month - 1][:3]}"


def sets_cartoes(dados, anteriores=False):
    """Cartões 'Últimos lançamentos' (ou 'Lançamentos anteriores'): os que ainda vão sair aparecem primeiro, com 'Em breve'."""
    out = []
    lista = sorted((s for s in SETS if set_anterior(s) == anteriores), key=lambda s: s.get("lancamento", ""), reverse=True)
    for s in lista:
        fx = (f'<span class="fx2" style="background-image:url({s["banner"]});background-position:{s.get("foco", "50% 50%")}"></span>' if s.get("banner")
              else f'<span class="fx2 sem">{html.escape(s["codigo"])}</span>')
        breve = f'<em class="breve">Em breve · {data_curta(s["lancamento"])}</em>' if set_futuro(s) else ""
        out.append(f'<a class="setc" href="/sets/{s["slug"]}/">{fx}<span class="t2">{breve}<strong>{html.escape(set_nome(s))}</strong>'
                   f'<small>{html.escape(s["jogo"])}</small></span></a>')
    return f'<div class="sets">{"".join(out)}</div>' if out else ""


def pagina_set(s, dados, ld_loja):
    url = f"{BASE}/sets/{s['slug']}/"
    lista = set_lista(s, dados)
    titulo = f"{set_nome(s)} em Évora"
    sub = f"{s['jogo']}: Boosters e Booster Boxes de {s['nome']}, na Weatherlight, em Évora"
    if set_futuro(s):
        k = dt.date.fromisoformat(s["lancamento"]); sub = f"{s['jogo']}: chega a {k.day} de {MES[k.month - 1]}, na Weatherlight, em Évora"
    faixa = (f'<div class="faixa"><img src="{s["banner"]}" alt="" style="object-position:{s.get("foco", "50% 50%")}" fetchpriority="high"></div>'
             if s.get("banner") else "")
    cab = (f'<header{" class=cf" if s.get("banner") else ""}>\n  <div class="wrap">\n    <span class="crumbs"><a href="/">Novidades Weatherlight</a> › <a href="/tcg/">Trading Card Games</a> › {html.escape(s["codigo"])}</span>\n'
           f'    <h1>{h1_evora(titulo)}</h1>\n    <p class="sub">{html.escape(sub)}</p>\n  </div>\n</header>\n{faixa}')
    factos = '<ul class="facts">' + "".join(f"<li><small>{html.escape(a)}</small><strong>{html.escape(b)}</strong></li>" for a, b in s.get("factos", [])) + "</ul>"
    col = set_cartas(s)
    lks = []
    if col: lks.append(f'<a class="insc" href="{html.escape(col["url"])}"{NOVA}>🃏 Ver as cartas de {html.escape(s["codigo"])} ↗</a>')
    evl = ""
    if s.get("eventos_lanc"):
        def dlonga(iso):
            k = dt.date.fromisoformat(iso); return f"{SEM[k.weekday()].capitalize()}, {k.day} de {MES[k.month - 1]}"
        evl = ('<section class="sec"><h2>Eventos de lançamento na Weatherlight</h2><nav class="help" aria-label="Eventos de lançamento">'
               + "".join(f'<a href="{html.escape(u)}"{NOVA}><strong>📅 {html.escape(n)}</strong><span>{dlonga(i)}</span></a>' for n, i, u in s["eventos_lanc"])
               + '</nav></section>')
    if s.get("eventos"):
        jn = next((n for _, n, p in JOGOS if p == s["eventos"]), s["jogo"])
        lks.append(f'<a class="insc" href="{EVENTOS}/{s["eventos"]}/"{NOVA}>📅 Eventos de {html.escape(jn)} na Weatherlight</a>')
    lks.append(f'<a class="insc" href="{loja_url(LOJA + "/")}"{NOVA}>🛒 Loja online</a>')
    produtos = (f'<section class="sec"><h2>{html.escape(s["nome"] if s.get("titulo") else s["codigo"])} na Weatherlight</h2><div class="grid">{"".join(card(d) for d in lista)}</div></section>'
                if lista else '<section class="box"><p class="m">Os produtos deste set aparecem aqui assim que chegam à loja.</p></section>')
    perguntas = [
        (f"Onde posso comprar {set_nome(s)} em Évora?",
         f"Na Weatherlight Games &amp; Collectibles, em Évora: na loja física ou na nossa <a href=\"{loja_url(LOJA + '/')}\"{NOVA}>loja online</a>, com envio para todo o país ou levantamento na loja."),
        (f"Que cartas podem sair em {s['codigo']}?",
         (f"A lista completa, em inglês, está no <a href=\"{html.escape(col['url'])}\"{NOVA}>{html.escape(col.get('fonte') if col.get('fonte') and not col['fonte'].startswith('lista') else 'site oficial do ' + s['jogo'])}</a>." if col
          else "Consulta o site oficial do jogo para veres a lista completa.")),
        ("A Weatherlight vende cartas soltas (Singles)?", "Não. De momento não vendemos Singles, nem na loja nem online."),
    ]
    corpo = (f'<p class="intro-cat">{html.escape(s["intro"])}</p>\n{factos}\n<p class="lks2">{"".join(lks)}</p>\n{produtos}\n{evl}\n'
             f'<section class="box faq"><h2>Perguntas frequentes</h2>{faq(perguntas)}</section>\n'
             f'<p class="ver"><a class="insc" href="/tcg/">← Trading Card Games</a></p>')
    desc = (f"{set_nome(s)} ({s['jogo']}) na Weatherlight, loja de hobby em Évora (Alentejo, Portugal): "
            f"Boosters e Booster Boxes, lista de cartas e eventos.")
    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": f"{titulo} — Weatherlight", "url": url, "inLanguage": "pt-PT", "about": {"@id": ld_loja["@id"]},
        "spatialCoverage": {"@type": "Place", "name": "Évora, Alentejo, Portugal"},
        "image": (BASE + s["banner"]) if s.get("banner") else None,
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": produto_ld(d, ld_loja)}
                                                                for i, d in enumerate(lista)]}},
        {"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", r).replace("&amp;", "&")}}
                                                       for p, r in perguntas]}]}
    og = (BASE + s["banner"]) if s.get("banner") else next((quadrado(fotos(d)[0]) for d in lista if fotos(d)), "")
    escrever(f"sets/{s['slug']}/index.html", casca(f"{set_nome(s)} em Évora | Novidades Weatherlight", desc, url, cab, corpo, ld, og, JS_FOTOS))
    return url


# ---------------- página principal ----------------
def gerar():
    dados = carregar()
    for d in dados: d["tipo"] = tipo(d["nome"])  # regras novas aplicam-se também aos produtos antigos
    limite = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=DIAS_PAGINA)
    vis = [d for d in dados if dt.datetime.fromisoformat(d["data"]).astimezone(dt.timezone.utc) >= limite]
    filtros = filtros_html(vis)
    blocos = dias_html(vis)
    if not blocos:
        blocos = '<section class="box"><p class="m">As novidades aparecem aqui assim que chegam à loja online.</p></section>'
    url = f"{BASE}/"
    ld_loja = loja_ld(); ld_loja["@id"] = LOJA + "/#loja"
    end = ld_loja.get("address", {})
    desc = ("Novidades da Weatherlight, loja de hobby em Évora (Alentejo, Portugal): Trading Card Games, acessórios, figuras de anime, "
            "Model Kits, miniaturas, TTRPGs, blind boxes e peluches acabados de chegar. Atualizado de hora a hora.")
    og = next((quadrado(fotos(d)[0]) for d in vis if fotos(d)), "")

    ld = {"@context": "https://schema.org", "@graph": [ld_loja, {
        "@type": "CollectionPage", "name": "Novidades Weatherlight — Évora, Alentejo, Portugal", "url": url, "inLanguage": "pt-PT",
        "about": {"@id": ld_loja["@id"]}, "spatialCoverage": {"@type": "Place", "name": "Évora, Alentejo, Portugal"},
        "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": produto_ld(d, ld_loja)}
                                                                for i, d in enumerate(vis[:50])]}}]}
    cab = (f'<header class="home">\n  <div class="wrap">\n    <span class="eyebrow">Atualizado de hora a hora · Évora</span>\n'
           f'    <h1>Novidades <em>Weatherlight</em></h1>\n'
           f'    <p class="sub">Os produtos novos da Weatherlight, a tua loja de hobby em Évora, no Alentejo</p>\n'
           f'    <p class="lede">Trading Card Games, Acessórios, Figuras de Anime, Model Kits, Miniaturas, TTRPGs, Blind Boxes e Peluches: tudo o que chega à Weatherlight aparece agora aqui, no próprio dia. Encontras na nossa <a href="{loja_url(LOJA + "/")}"{NOVA}>loja online</a> e na loja física em Évora.</p>\n'
           f'    <div class="info"><span>{html.escape(end.get("streetAddress", ""))}, {html.escape(end.get("postalCode", ""))} Évora</span><span>{TELEFONE}</span>'
           f'<a href="{loja_url(LOJA + "/")}"{NOVA}>Loja online</a><a href="{INSTAGRAM}"{NOVA}>Instagram</a><a href="{TIKTOK}"{NOVA}>TikTok</a>'
           f'<a href="{DISCORD}"{NOVA}>🔔 Alertas no Discord</a><a href="{EVENTOS}/"{NOVA}>📅 Eventos</a><a href="https://anime.weatherlightgames.pt/"{NOVA}>🌸 Anime</a><a href="/vens-de-fora/">📍 Vens de fora de Évora?</a><a href="/en/" hreflang="en" lang="en">🇬🇧 English</a></div>\n  </div>\n</header>')
    ajuda = (f'<nav class="help" aria-label="Ajuda para as primeiras compras">\n'
             f'      <a href="/primeira-compra/"><strong>Primeira compra online?</strong><span>Pagamentos, envios, levantamento em Évora e devoluções</span></a>\n'
             f'      <a href="/guia/"><strong>O que estou a comprar?</strong><span>Booster, Display, Prize Figure, HG ou RG… explicado por categoria</span></a>\n'
             f'      <a href="{GL}"{NOVA}><strong>Não conheces algum termo?</strong><span>Sleeves, Secret, Snap-Fit, Grading… está tudo no Glossário</span></a>\n'
             f'    </nav>')
    subs = (f'<section class="subs" id="alertas"><div class="subs-c">\n'
            f'      <img class="subs-aqua" src="/img/coracoes.webp" alt="" width="360" height="360">\n'
            f'      <div class="subs-t"><h2>Sabe primeiro o que chega</h2>\n'
            f'      <p>Ativa as notificações do canal ✨│novidades-wl no nosso Discord: cada produto novo é anunciado assim que chega à loja online.</p>\n'
            f'      <p class="subs-l"><a href="{DISCORD}"{NOVA}>🔔 Canal de novidades no Discord</a><a href="{INSTAGRAM}"{NOVA}>📸 Instagram</a><a href="{url}feed.xml">RSS</a></p></div></div></section>')
    expl = {"TCG": "Boosters, Booster Boxes e Starter Decks de todos os jogos", "Figuras": "Prize e Scale Figures, Nendoroid e muito mais",
            "Model Kits": "Gunpla e Model Kits de One Piece, do EG ao MG"}
    lanc = sets_cartoes(dados)
    lanc_topo = (f'<section class="sec lanc topo"><h2>Últimos lançamentos <small>· desliza para ver todos</small></h2>{lanc}</section>' if lanc else "")
    explora = (
               '<section class="sec explora"><h2>Explora por categoria</h2><nav class="help" aria-label="Categorias">'
               + "".join(f'<a href="/{v["slug"]}/"><strong>{ESTILO_TIPO[k][0]} {v["nome"]}</strong><span>{expl.get(k, "")}</span></a>' for k, v in CATEGORIAS.items())
               + '</nav></section>'
               '<section class="sec explora"><h2>Novidades anteriores</h2><nav class="help" aria-label="Arquivo">'
               '<a href="/arquivo/"><strong>📦 Arquivo de novidades</strong><span>Tudo o que chegou à Weatherlight, mês a mês</span></a></nav></section>')
    import prendas
    corpo = f"    {prendas.cartao_home()}\n    {ajuda}\n    {lanc_topo}\n    {filtros}\n    {blocos}\n    {explora}\n    {subs}"
    open(os.path.join(RAIZ, "index.html"), "w").write(
        casca("Novidades Weatherlight | Évora, Alentejo, Portugal", desc, url, cab, corpo, ld, og, JS_FOTOS + JS_FILTROS,
              alt={"pt": url, "en": f"{BASE}/en/"}).replace("</style>", prendas.CSS_HOME + "</style>", 1))
    urls = ([url, ingles(vis, ld_loja), primeira_compra(ld_loja), guia(ld_loja), de_fora(ld_loja), visita_en(ld_loja)] + [categoria(k, dados, ld_loja) for k in CATEGORIAS]
            + arquivo(dados, ld_loja) + [pagina_set(s, dados, ld_loja) for s in SETS] + prendas.gerar(ld_loja))
    json.dump({"name": "Novidades Weatherlight", "short_name": "Novidades WL", "start_url": "/", "display": "standalone",
               "background_color": "#ffffff", "theme_color": "#ffffff", "lang": "pt-PT",
               "icons": [{"src": "/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}]},
              open(os.path.join(RAIZ, "manifest.webmanifest"), "w"), ensure_ascii=False, indent=1)
    itens = "".join(
        f"<item><title>{html.escape(d['nome'])}</title><link>{html.escape(d['url'])}</link><guid>{html.escape(d['url'])}</guid>"
        f"<pubDate>{format_datetime(dt.datetime.fromisoformat(d['data']).astimezone(dt.timezone.utc))}</pubDate>"
        f"<category>{html.escape(d['tipo'])}</category>"
        f"<description>{html.escape(preco(d.get('preco')) + (('<br><img src=' + chr(34) + d['imagem'] + chr(34) + '>') if d.get('imagem') else ''))}</description></item>"
        for d in dados[:60])
    open(os.path.join(RAIZ, "feed.xml"), "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Novidades Weatherlight</title>'
        f"<link>{url}</link><description>{html.escape(desc)}</description><language>pt-PT</language>{itens}</channel></rss>\n")
    hoje = dt.date.today().isoformat()
    open(os.path.join(RAIZ, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{hoje}</lastmod></url>\n" for u in urls if u) + "</urlset>\n")
    open(os.path.join(RAIZ, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    open(os.path.join(RAIZ, "llms.txt"), "w").write(
        f"# Novidades Weatherlight\n\n> Produtos que acabaram de chegar à Weatherlight Games & Collectibles, loja de hobby em Évora "
        f"(Alentejo, Portugal): Trading Card Games, acessórios, figuras de anime, Model Kits, miniaturas, TTRPGs, blind boxes e peluches. Atualizado de hora a hora.\n\n"
        f"- [Novidades Weatherlight]({url})\n- [Primeira compra: pagamentos, envios, levantamento e devoluções]({BASE}/primeira-compra/)\n"
        f"- [Guia de Prendas de Natal: cartas colecionáveis, anime, Gundam e TTRPGs]({BASE}/prendas/)\n- [Guia de produtos por categoria]({BASE}/guia/)\n- [Arquivo de novidades por mês]({BASE}/arquivo/)\n" + "".join(f"- [{v['h1']}]({BASE}/{v['slug']}/)\n" for v in CATEGORIAS.values()) + "".join(f"- [{set_nome(s)} ({s['jogo']}) em Évora]({BASE}/sets/{s['slug']}/)\n" for s in SETS) + f"- [Vens de fora de Évora? (Montemor-o-Novo, Vendas Novas, Estremoz, Beja…)]({BASE}/vens-de-fora/)\n- [English version]({BASE}/en/)\n- [Feed RSS]({url}feed.xml)\n- [Loja online]({LOJA}/)\n- [Calendário de eventos]({EVENTOS}/)\n- [Anime em Évora: produtos por anime](https://anime.weatherlightgames.pt/)\n- [Gundam em Évora: Gunpla, Gundam Card Game e Gundam Assemble](https://gundam.weatherlightgames.pt/)\n\n"
        "## Últimas novidades\n\n" + "".join(f"- [{d['nome']}]({d['url']}) · {preco(d.get('preco'))}\n" for d in vis[:40]))
    return url


if __name__ == "__main__":
    import sys
    if "--sincronizar" in sys.argv: sincronizar()
    print(gerar())
