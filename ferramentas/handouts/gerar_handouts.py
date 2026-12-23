#!/usr/bin/env python3
"""Gera em PNG os handouts da campanha a partir do texto das próprias notas.

Uso, na raiz do cofre:
    python3 ferramentas/handouts/gerar_handouts.py                 # todos
    python3 ferramentas/handouts/gerar_handouts.py doc-rx-13 s02g  # só os citados

Cada imagem sai em Imagens/Handouts/h_<chave>.png. O texto é o bloco de citação
da seção indicada na tabela HANDOUTS: edite a nota e rode de novo.
Precisa de um Chrome ou Chromium instalado (o do Flatpak serve).
A letra de mão é a Caveat (SIL Open Font License), em ferramentas/handouts/fontes/.
"""
import base64
import html
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "Imagens" / "Handouts"
SAIDA_PDF = RAIZ / "Galpão 09" / "3º Andar (Subterrâneo - Toca do Rato)"
BUILD = Path(__file__).resolve().parent / ".build"
FONTE_MAO = Path(__file__).resolve().parent / "fontes" / "Caveat[wght].ttf"
ESCALA = 1.5

T = "Galpão 09/1º Andar (Térreo)/"
T1 = T + "Sala T-01 (Recepção e Doca)/"
T2 = T + "Sala T-02 (Farmacodinâmica G-IX)/"
T3A = T + "Sala T-03 (Bioenergia e Anomalias)/Estação 3A/"
T3B = T + "Sala T-03 (Bioenergia e Anomalias)/Estação 3B/"
T3C = T + "Sala T-03 (Bioenergia e Anomalias)/Estação 3C/"
T4 = T + "Sala T-04 (Câmara Criogênica)/"
T5 = T + "Sala T-05 (Banco de Provas)/"
T6 = T + "Sala T-06 (Acesso Vertical)/"
A2 = "Galpão 09/2º Andar (Corporativo)/"
E1 = A2 + "Sala E-01 (Recepção Executiva)/"
E2 = A2 + "Sala E-02 (Jurídico e Compliance)/"
E3 = A2 + "Sala E-03 (Reuniões e Nexus)/"
E4 = A2 + "Sala E-04 (Arquivo Morto)/"
E5 = A2 + "Sala E-05 (CFTV e Servidores)/"
E6 = A2 + "Sala E-06 (Diretoria Regional)/"
A3 = "Galpão 09/3º Andar (Subterrâneo - Toca do Rato)/"
S00 = A3 + "Sala S-00 (Observatório e Armaria)/"
S02 = A3 + "Zona S-02 (Biotelemetria Brie)/"
M1 = A3 + "Zona S-01 (Oscorp-Stacy)/Mesa S-01/"
M2 = S02 + "Mesa S-02/"
M3 = A3 + "Zona S-03 (Engenharia Ramal B-00)/Mesa S-03/"

RESUMO = r"(Versão resumida|Resumo d)"
HANDOUT = r"Handout (digital|para|físico)"
MESA = r"Versão resumida"

# chave: (nota, seção, estilo, texto do carimbo/título da janela)
HANDOUTS = {
    "doc-rx-01": (T2 + "DOC-RX-01 - Estudo Farmacodinâmico da Fórmula Goblin.md", RESUMO, "roxxon", "RESTRITO"),
    "doc-rx-01b": (T2 + "DOC-RX-01B - Relatório Clínico Censurado - Caso Stacy.md", RESUMO, "roxxon", "CENSURADO"),
    "doc-rx-02": (T3A + "DOC-RX-02 - Extração Bioenergética em Organismos Klyntar.md", RESUMO, "roxxon", "RESTRITO"),
    "doc-rx-03": (T3C + "DOC-RX-03 - Dossiê Bioelétrico - Vigilante Aracnídeo Secundário.md", RESUMO, "roxxon", "PRIORIDADE ALFA"),
    "doc-rx-04": (T3B + "DOC-RX-04 - Registro de Incidentes e Matriz de Vilões.md", RESUMO, "roxxon", "RESTRITO"),
    "doc-rx-05": (E3 + "DOC-RX-05 - Estudo de Ressonância Nexus - Evento Ponte vs. Ativo NX-01.md", RESUMO, "roxxon", "ÔMEGA-4"),
    "doc-rx-06": (E2 + "DOC-RX-06 - Memorando Jurídico e Auditoria de Passivos (Arquivo Oscorp-Stacy).md", RESUMO, "roxxon", "CONFIDENCIAL"),
    "doc-rx-07": (T4 + "DOC-RX-07 - Inventário Criogênico - Super Soldado e Precursores Goblin.md", RESUMO, "roxxon", "USO MILITAR"),
    "doc-rx-08": (T4 + "DOC-RX-08 - Dossiê de Engenharia Reversa - Projeto Aracnídeo.md", RESUMO, "roxxon", "RESTRITO"),
    "doc-rx-09": (T5 + "DOC-RX-09 - Logs de Ensaios de Replicação de Poderes.md", RESUMO, "roxxon", "RESTRITO"),
    "doc-rx-10": (T5 + "DOC-RX-10 - Projeto Martelo (Tentativa Fracassada de Replicação do Mjolnir).md", RESUMO, "roxxon", "CANCELADO"),
    "doc-rx-11": (E2 + "DOC-RX-11 - Dossiê Conceitual - Seres Nexus, Pontos Nexus e Eventos Canônicos.md", RESUMO, "roxxon", "FONTE-ZERO"),
    "doc-rx-12": (E5 + "DOC-RX-12 - Relatório de Falha de Segurança - Evasão do Carnificina.md", RESUMO, "roxxon", "SIGILO INTERNO"),
    "doc-rx-13": (E6 + "DOC-RX-13 - Contratos Militares e Relatório Executivo (Cofre E-06).md", RESUMO, "roxxon", "NÃO DIGITALIZAR"),
    "doc-rx-14": (E6 + "DOC-RX-14 - Memorando de Dissipação Térmica (Túneis de Astoria).md", RESUMO, "roxxon", "CONFIDENCIAL"),
    "doc-rx-15": (E6 + "DOC-RX-15 - Planta e Relatório de Apropriação Tecnológica (Rick Mason).md", RESUMO, "roxxon", "NÃO CIRCULAR"),
    "doc-rx-16": (E6 + "DOC-RX-16 - Fatura Hospitalar e Ordem de Custeio Condicional (UTI).md", RESUMO, "clinica", "CONDICIONAL"),
    "doc-rx-17": (M1 + "DOC-RX-17 - Arquivo Oscorp-Stacy Completo (Sem Censura).md", RESUMO, "roxxon", "SEM CENSURA"),
    "doc-rx-18": (M2 + "DOC-RX-18 - Prontuário Biométrico de Brie Fromage (Ativo NX-01).md", RESUMO, "roxxon", "ULTRASSECRETO"),
    "doc-rx-19": (M3 + "DOC-RX-19 - Engenharia de Carga, Telemetria Banda R-616 e Controle C-04.md", RESUMO, "roxxon", "SEM CENSURA"),
    "sub-15": (M1 + "OSC-GEN-NO-PRV-07 - Dossiê de Filiação e Tutela - Gabriel e Sarah Stacy.md", RESUMO, "oscorp", "PESSOAL"),
    "sub-16": (M1 + "OSC-MED-STC-01 - Prontuário Clínico Oscorp - Gabriel e Sarah Stacy.md", RESUMO, "oscorp", "RESTRITO"),
    "toc-ops-2240": (S00 + "TOC-OPS-2240 - Ordem Tática da Guarnição da Toca.md", RESUMO, "tatico", "PROTOCOLO TOCA"),
    "osb-knd-00": (M1 + "OSB-KND-00 - Registro Clandestino Norman e Anomalia Kindred.md", RESUMO, "arquivo-negro", "ACESSO GUEST-OSB"),
    "nx-01-black": (M2 + "NX-01-BLACK - Dossiê Black-Site Brie e Ressonância Nexus.md", RESUMO, "nexus-black", "NÍVEL ÔMEGA-3"),
    "sub-eng-b00": (M3 + "SUB-ENG-B00 - Esquemático de Carga Ramal B-00 e Alerta Térmico.md", RESUMO, "blueprint", "RAMAL B-00 / 2,9 MW"),

    "manifestos": (T1 + "Manifestos de Carga e Triagem (T-01).md", HANDOUT, "prancheta", ""),
    "arac-02": (T3C + "Evidências Bioelétricas (Sujeito ARAC-02).md", HANDOUT, "terminal", "ESTAÇÃO 3C — telemetria"),
    "lotes": (T4 + "Lotes Forenses Criogênicos (-18 °C).md", HANDOUT, "terminal", "SALA T-04 — inventário"),
    "painel-t06": (T6 + "Painel de Telemetria de Carga (82% Superior).md", HANDOUT, "terminal", "SALA T-06 — painel elétrico"),
    "escala": (T1 + "Escala de Cientistas do Setor - Computador da Recepção (T-01).md", HANDOUT, "intranet", "ponto-cientifico"),
    "diretorio": (T1 + "Diretório de Locais - Computador da Recepção (T-01).md", MESA, "intranet", "diretorio"),
    "legenda-klyntar": (T3A + "Legenda de Codinomes Klyntar (T-03).md", MESA, "terminal", "ESTAÇÃO 3A — codinomes"),
    "fotos-cheese": (T3C + "Pertences Pessoais do Pesquisador Cheese (T-03).md", MESA, "fotos", ""),

    "tablet-e01": (E1 + "Tablet de Registro e Circular Nível 3 (E-01).md", HANDOUT, "intranet", "visitantes"),
    "planilhas": (E2 + "Contratos de Fachada e Planilhas (Projeto Fonte-Zero).md", HANDOUT, "intranet", "PROJETO_FONTE_ZERO_CONSOLIDADO.xlsx"),
    "console-e03": (E3 + "Console e Tela Panorâmica de Ressonância Nexus (E-03).md", HANDOUT, "terminal", "SALA E-03 — ressonância"),
    "plantas": (E4 + "Plantas Clandestinas do Galpão 09 (Astoria-09).md", HANDOUT, "planta", ""),
    "agenda": (E1 + "Mesa e Agenda de Sandi Brandenburg (E-01).md", HANDOUT, "intranet", "agenda"),
    "manual-selos": (E5 + "Manual dos 3 Selos e Console CFTV (E-05).md", MESA, "roxxon", "CONTENÇÃO"),
    "espolio": (E4 + "Caixa Selada - Espólio Stacy (E-04).md", MESA, "arquivo", "ESPÓLIO STACY — ENCERRADO"),
    "cartao-n3": (E6 + "Cartão de Acesso Nível 3 e Contratos Militares (Cofre E-06).md", MESA, "cartao", ""),

    "terminal-s01": (M1 + "Terminal de Arquivo Mestre Oscorp-Stacy (S-01).md", r"O que aparece", "terminal", "ESTAÇÃO S-01 — arquivo mestre"),
    "carta-norman": (M1 + "Cofre de Mesa, Carta de Norman e Frascos GF-01 (S-01).md", MESA, "carta-verde", "OSCORP"),
    "monitor-s02": (M2 + "Console de Biotelemetria e Interfone de Brie (S-02).md", r"O que aparece", "terminal", "ESTAÇÃO S-02 — biotelemetria"),
    "telemetria-s03": (M3 + "Terminal de Telemetria Banda R-616 e Log de Krieger (S-03).md", r"O que aparece", "terminal", "ESTAÇÃO S-03 — banda R-616"),

    "post-it": (S02 + "Estação S-02 - Prontuário Biométrico de Brie Fromage (Ativo NX-01).md", r"Peças da mesa", "postit", ""),
    "s02a": (M2 + "S02-A - Ordem de Convocação Noturna.md", MESA, "roxxon", "ENTREGA EM MÃOS"),
    "s02b": (M2 + "S02-B - Folha de Plantão do Interfone.md", MESA, "folha", ""),
    "s02c": (M2 + "S02-C - Laudo Neurológico da Mãe.md", MESA, "clinica", "RESTRITO"),
    "s02e": (M2 + "S02-E - Cartão de Krieger e Declaração.md", MESA, "caderno", ""),
    "s02f": (M2 + "S02-F - Caderno de Cheese.md", MESA, "caderno", ""),
    "s02g": (M2 + "S02-G - Carta a Nǎilào.md", MESA, "carta", ""),
    "s02h": (M2 + "S02-H - Carta para Brie.md", MESA, "carta", ""),
    "bilhete-nailao": (M2 + "S02-D - Celular e Bilhete da Mãe.md", r"Bilhete da geladeira", "bilhete", ""),
}


# ---------------------------------------------------------------- leitura
def bloco_da_secao(nota: Path, secao: str) -> list[str]:
    """Linhas de citação da primeira seção '## <secao>...' da nota, sem o '>' externo."""
    linhas = nota.read_text(encoding="utf-8").split("\n")
    for i, linha in enumerate(linhas):
        if re.match(r"## " + secao, linha):
            break
    else:
        raise ValueError(f"seção '{secao}' não encontrada em {nota.name}")
    saida, dentro = [], False
    for linha in linhas[i + 1:]:
        if linha.startswith("## "):
            break
        if linha.startswith(">"):
            if linha.startswith("> [!abstract]- Texto"):
                continue
            conteudo = re.sub(r"^> ?", "", linha)
            conteudo = re.sub(r"^\[!\w+\][-+]?\s*(.*)$", lambda m: f"*{m.group(1)}*" if m.group(1) else "", conteudo)
            saida.append(conteudo)
            dentro = True
        elif dentro and not linha.strip():
            saida.append("")
            dentro = False
    if not any(x.strip() for x in saida):
        raise ValueError(f"seção '{secao}' sem bloco de citação em {nota.name}")
    return saida


# ---------------------------------------------------------------- markdown
def em_linha(s: str) -> str:
    codigos = []

    def guarda(m):
        codigos.append(m.group(1))
        return f"\x01{len(codigos) - 1}\x01"

    s = re.sub(r"`([^`]*)`", guarda, s)
    s = re.sub(r"!\[\[[^\]]*\]\]", "", s)
    s = re.sub(r"\[\[([^\]]*?)\\?\|([^\]]*)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]#]*)(#[^\]]*)?\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = html.escape(s, quote=False)
    s = re.sub(r"&lt;(/?(?:br|sup))\s*/?&gt;", r"<\1>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?![\s*])(.+?)(?<![\s*])\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
    return re.sub(r"\x01(\d+)\x01", lambda m: f"<code>{html.escape(codigos[int(m.group(1))])}</code>", s)


def tabela(linhas):
    def celulas(l):
        l = l.strip().replace("\\|", "\x02").strip("|")
        return [c.replace("\x02", "|").strip() for c in l.split("|")]

    cab, corpo = celulas(linhas[0]), [celulas(l) for l in linhas[2:]]
    h = "".join(f"<th>{em_linha(c)}</th>" for c in cab)
    b = "".join("<tr>" + "".join(f"<td>{em_linha(c)}</td>" for c in r) + "</tr>" for r in corpo)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def markdown(linhas: list[str]) -> str:
    saida, i, n = [], 0, len(linhas)
    item = re.compile(r"^(\s*)([*-]|\d+\.)\s+(.*)$")
    while i < n:
        l = linhas[i]
        if not l.strip():
            i += 1
        elif l.lstrip().startswith(">"):
            sub = []
            while i < n and linhas[i].lstrip().startswith(">"):
                c = re.sub(r"^\s*> ?", "", linhas[i])
                sub.append(re.sub(r"^\[!\w+\][-+]?.*$", "", c))
                i += 1
            saida.append(f"<blockquote>{markdown(sub)}</blockquote>")
        elif re.match(r"^\s*---+\s*$", l):
            saida.append("<hr>")
            i += 1
        elif m := re.match(r"^(#{1,6})\s+(.*)$", l):
            saida.append(f"<h3>{em_linha(m.group(2))}</h3>")
            i += 1
        elif l.lstrip().startswith("|"):
            t = []
            while i < n and linhas[i].lstrip().startswith("|"):
                t.append(linhas[i])
                i += 1
            saida.append(tabela(t))
        elif item.match(l):
            tag = "ol" if item.match(l).group(2)[0].isdigit() else "ul"
            itens = []
            while i < n and (m := item.match(linhas[i])):
                nivel = "sub" if len(m.group(1)) >= 2 else ""
                itens.append(f'<li class="{nivel}">{em_linha(m.group(3))}</li>')
                i += 1
            saida.append(f"<{tag}>{''.join(itens)}</{tag}>")
        else:
            par = []
            while i < n and linhas[i].strip() and not linhas[i].lstrip().startswith((">", "|", "#")) \
                    and not item.match(linhas[i]) and not re.match(r"^\s*---+\s*$", linhas[i]):
                par.append(em_linha(linhas[i].rstrip()))
                i += 1
            if not par:  # linha que começa com marcador sem casar nenhum bloco
                par.append(em_linha(linhas[i]))
                i += 1
            saida.append(f"<p>{'<br>'.join(par)}</p>")
    return "".join(saida)


# ---------------------------------------------------------------- modelos
BASE = """
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html,body{margin:0;padding:0}
@page{size:A4;margin:6mm}
@media print{#pag{width:100%;padding:0} .folha{box-shadow:none;padding:18px 26px;font-size:13.8px;line-height:1.34} .mao{font-size:19px!important;line-height:1.22!important} p{margin:0 0 6px} li{margin-bottom:4px}}
#pag{width:900px;padding:34px;position:relative}
.folha{position:relative;padding:40px 46px;font-size:17px;line-height:1.5;box-shadow:0 8px 24px rgba(0,0,0,.35)}
p{margin:0 0 12px} h3{font-size:18px;margin:16px 0 8px}
hr{border:0;border-top:1px solid currentColor;opacity:.25;margin:16px 0}
table{width:100%;border-collapse:collapse;margin:8px 0 16px;font-size:14.5px;line-height:1.4}
th,td{border:1px solid rgba(128,128,128,.45);padding:7px 9px;text-align:left;vertical-align:top}
ul,ol{margin:0 0 12px;padding-left:24px} li{margin-bottom:6px} li.sub{margin-left:22px}
code{font-family:'DejaVu Sans Mono','Liberation Mono',monospace;font-size:.86em;background:rgba(128,128,128,.14);padding:0 4px;border-radius:3px;overflow-wrap:anywhere}
blockquote{margin:8px 0 14px;padding:4px 16px;border-left:4px solid rgba(128,128,128,.5)}
.carimbo{position:absolute;right:26px;top:14px;transform:rotate(7deg);border:3px solid #b3261e;color:#b3261e;font:bold 15px 'Liberation Sans',sans-serif;letter-spacing:2px;padding:3px 11px;opacity:.85;background:rgba(255,255,255,.75)}
.mao{font-family:'Caveat','Caladea',serif;font-size:29px;line-height:1.4;color:#1b2a5c}
.mao,.pola div,td:nth-child(4){font-feature-settings:'calt' 0}
.mao em{font-style:normal} .mao strong{font-weight:700}
"""

CSS = {
    "roxxon": "body{background:#4a4845} .folha{background:#fbfaf6;color:#1d1c1a;font-family:'Liberation Sans','DejaVu Sans',sans-serif;padding-top:0}"
              ".marca{margin:0 -46px 26px;padding:18px 46px;background:#8c1d18;color:#fff}.marca b{font-size:27px;letter-spacing:9px}.marca small{display:block;font-size:11px;letter-spacing:5px;opacity:.8}"
              ".carimbo{top:84px} thead th{background:#ece7de}",
    "clinica": "body{background:#8fa3b5} .folha{background:#fff;color:#1c2430;font-family:'Carlito','Liberation Sans',sans-serif;font-size:18px;padding-top:0}"
               ".marca{margin:0 -46px 26px;padding:18px 46px;border-bottom:5px solid #1d4e89;color:#1d4e89}.marca b{font-size:25px;letter-spacing:2px}.marca small{display:block;font-size:13px;letter-spacing:3px}"
               ".carimbo{top:80px} thead th{background:#e3ecf5} table{font-size:15.5px}",
    "oscorp": "body{background:#2e3a31} .folha{background:#f3eeda;color:#23241f;font-family:'Liberation Serif','Nimbus Roman',serif;font-size:18px;padding-top:0}"
              ".marca{margin:0 -46px 26px;padding:16px 46px;border-bottom:6px double #1f5c3a;color:#1f5c3a}.marca b{font-size:30px;letter-spacing:12px}.marca small{display:block;font-size:12px;letter-spacing:4px}"
              ".carimbo{top:78px} table{font-size:15.5px}",
    "terminal": "body{background:#05080f} .folha{background:#0c1626;color:#cfe6ef;font-family:'DejaVu Sans Mono','Liberation Mono',monospace;font-size:15px;padding-top:0;border:1px solid #2b4a6b}"
                ".barra{margin:0 -46px 24px;padding:11px 20px;background:#17304d;color:#8fd8ff;font-size:13px;letter-spacing:2px}"
                "strong{color:#7dffbf} em{color:#ffd479} code{background:#1c3352;color:#fff} thead th{background:#17304d} table{font-size:13px} blockquote{border-left-color:#7dffbf}",
    "intranet": "body{background:#7d8894} .folha{background:#fff;color:#20262d;font-family:'Liberation Sans','DejaVu Sans',sans-serif;padding-top:0;border-radius:10px}"
                ".barra{margin:0 -46px 24px;padding:10px 16px;background:#dde3ea;border-radius:10px 10px 0 0;font-size:13px;color:#566}"
                ".barra i{display:inline-block;width:12px;height:12px;border-radius:6px;background:#c9605a;margin-right:6px}.barra i+i{background:#d9b25a}.barra i+i+i{background:#6fae6a}"
                ".barra span{display:inline-block;margin-left:14px;background:#fff;padding:3px 14px;border-radius:12px} thead th{background:#8c1d18;color:#fff}",
    "prancheta": "body{background:#6b4a2f} #pag{padding-top:70px} .folha{background:#fdfcf7;color:#222;font-family:'Liberation Sans',sans-serif}"
                 ".clipe{position:absolute;left:330px;top:-48px;width:240px;height:72px;border-radius:14px 14px 6px 6px;background:linear-gradient(#e8e8e8,#8d9196);box-shadow:0 4px 8px rgba(0,0,0,.4)}",
    "planta": "body{background:#0b2440} .folha{background:#12395f;color:#e8f4ff;font-family:'DejaVu Sans Mono',monospace;font-size:15px;border:2px solid #cfe6ff;"
              "background-image:linear-gradient(rgba(255,255,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.07) 1px,transparent 1px);background-size:24px 24px}"
              "code{background:rgba(255,255,255,.16)} svg{display:block;width:100%;margin:6px 0 18px}",
    "arquivo": "body{background:#4d3a26} #pag{padding-top:66px} .folha{background:#e6cf9a;color:#2a2114;font-family:'Nimbus Mono PS','Liberation Mono',monospace;font-size:17px}"
               ".aba{position:absolute;left:0;top:-34px;background:#e6cf9a;padding:8px 26px;border-radius:10px 10px 0 0;font-weight:bold;letter-spacing:2px;font-size:15px}",
    "folha": "body{background:#4a4845} .folha{background:#fdfdf9;color:#222;font-family:'Liberation Sans',sans-serif}"
             "td:nth-child(4){font-family:'Caveat','Caladea',serif;color:#1b2a5c;font-size:23px;line-height:1.15;width:34%} td:nth-child(4) em{font-style:normal} thead th{background:#e9e9e2}",
    "caderno": "body{background:#3b3029} .folha{background:#fbf8ee;background-image:repeating-linear-gradient(transparent 0 33px,#b9cbe0 33px 34px);padding-left:92px;padding-top:34px}"
               ".folha:before{content:'';position:absolute;left:68px;top:0;bottom:0;width:2px;background:#d98a8a}",
    "carta": "body{background:#43362c} .folha{background:#f6efdd;padding:54px 66px}",
    "carta-verde": "body{background:#2e3a31} .folha{background:#f3eeda;padding:0 66px 50px} .folha .mao{color:#1d6b3a;font-size:30px}"
                   ".marca{margin:0 -66px 30px;padding:16px 66px;border-bottom:6px double #1f5c3a;color:#1f5c3a;font-family:'Liberation Serif',serif}.marca b{font-size:30px;letter-spacing:12px}",
    "bilhete": "body{background:#cfd6da} #pag{width:640px;padding-top:60px} .folha{background:#ffee9e;padding:56px 44px 40px;transform:rotate(-1.4deg)} .folha .mao{font-size:34px}"
               ".ima{position:absolute;left:240px;top:-30px;width:84px;height:62px}",
    "postit": "body{background:#2b3138} #pag{width:640px} .folha{background:#fff27a;padding:56px 48px;transform:rotate(1.2deg);min-height:340px} .folha .mao{font-size:38px;line-height:1.45}",
    "fotos": "body{background:#6a513a} .folha{background:transparent;box-shadow:none;padding:0}"
             ".polas{display:flex;gap:28px;justify-content:center;margin-bottom:26px}.pola{background:#fff;padding:14px 14px 18px;box-shadow:0 8px 18px rgba(0,0,0,.4);width:380px}.pola svg{width:100%;display:block}.pola div{font:24px 'Caveat','Caladea',serif;color:#333;margin-top:10px;text-align:center}"
             ".pola:first-child{transform:rotate(-2.5deg)}.pola:last-child{transform:rotate(2deg)}.papel{background:#f6efdd;padding:36px 46px;box-shadow:0 8px 18px rgba(0,0,0,.4)}",
    "cartao": "body{background:#2b2d30} .folha{background:transparent;box-shadow:none;padding:0}.cartao{margin:0 auto 24px;width:620px;display:block}"
              ".verso{width:620px;margin:0 auto;background:#f4f4f1;color:#222;border-radius:14px;padding:22px 30px;font:16px 'Liberation Sans',sans-serif}",
    "tatico": "body{background:#1b1f1c} .folha{background:#252a26;color:#e4e8df;font-family:'DejaVu Sans Mono','Liberation Mono',monospace;font-size:15px;padding-top:0;border:2px solid #5c6b57}"
              ".marca-tat{margin:0 -46px 24px;padding:14px 46px;background:#3a4437;border-bottom:4px solid #c9a227;color:#f5e6a3;letter-spacing:3px}.marca-tat b{font-size:21px}.marca-tat small{display:block;font-size:11px;opacity:.85;margin-top:2px}"
              "strong{color:#f5e6a3} code{background:#171b18;color:#c8e6c9} thead th{background:#3a4437;color:#f5e6a3}",
    "arquivo-negro": "body{background:#160d0d} .folha{background:#1f1616;color:#e8ded8;font-family:'Liberation Serif','Nimbus Roman',serif;font-size:17px;padding-top:0;border:1px solid #6b2424}"
                     ".marca-neg{margin:0 -46px 24px;padding:16px 46px;background:#381212;border-bottom:3px solid #b3261e;color:#f2c6c2;font-family:'Liberation Sans',sans-serif}.marca-neg b{font-size:22px;letter-spacing:5px}.marca-neg small{display:block;font-size:11px;letter-spacing:3px;opacity:.85}"
                     "strong{color:#ff8a80} code{background:#331515;color:#ffd8d6} blockquote{border-left-color:#b3261e;background:rgba(179,38,30,.08);padding:10px 16px}",
    "nexus-black": "body{background:#091118} .folha{background:#0f1c26;color:#d6edf8;font-family:'Liberation Sans','DejaVu Sans',sans-serif;font-size:16px;padding-top:0;border:1px solid #26738e}"
                   ".marca-nx{margin:0 -46px 24px;padding:16px 46px;background:linear-gradient(90deg,#0b3b4e,#135872);border-bottom:3px solid #38d6f5;color:#e0f9ff}.marca-nx b{font-size:22px;letter-spacing:4px}.marca-nx small{display:block;font-size:11px;letter-spacing:3px;color:#7ee8ff}"
                   "strong{color:#5ce1ff} code{background:#173142;color:#aaf0ff} thead th{background:#124459;color:#aaf0ff}",
    "blueprint": "body{background:#081b2e} .folha{background:#0d2b47;color:#e3f1ff;font-family:'DejaVu Sans Mono','Liberation Mono',monospace;font-size:15px;padding-top:0;border:2px solid #7ab8f5;"
                 "background-image:linear-gradient(rgba(122,184,245,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(122,184,245,.08) 1px,transparent 1px);background-size:22px 22px}"
                 ".marca-bp{margin:0 -46px 24px;padding:14px 46px;background:#081e33;border-bottom:3px dashed #ff9f43;color:#ffd099}.marca-bp b{font-size:20px;letter-spacing:3px}.marca-bp small{display:block;font-size:11px;letter-spacing:2px;color:#9cc9f7}"
                 "strong{color:#ffbe76} code{background:rgba(255,255,255,.14);color:#fff}",
}

MARCA = {
    "roxxon": "<div class='marca'><b>ROXXON</b><small>ENERGY CORPORATION</small></div>",
    "clinica": "<div class='marca'><b>ST. JUDE</b><small>PRIVATE NEUROLOGICAL CLINIC — NEW YORK</small></div>",
    "oscorp": "<div class='marca'><b>OSCORP</b><small>INDUSTRIES</small></div>",
    "carta-verde": "<div class='marca'><b>OSCORP</b></div>",
}

JITTER = """
<script>
const acaso=i=>{const x=Math.sin(i*12.9898)*43758.5453;return x-Math.floor(x)};
let n=0;
const andar=no=>[...no.childNodes].forEach(c=>{
  if(c.nodeType===3){const f=document.createDocumentFragment();
    c.textContent.split(/(\\s+)/).forEach(w=>{if(!w.trim()){f.appendChild(document.createTextNode(w));return}
      n++;const s=document.createElement('span');s.style.display='inline-block';
      s.style.transform=`translateY(${(acaso(n)-.5)*2.6}px) rotate(${(acaso(n+99)-.5)*2.8}deg)`;s.textContent=w;f.appendChild(s)});
    c.replaceWith(f)}
  else if(c.nodeType===1)andar(c)});
document.querySelectorAll('.mao').forEach(andar);
const medir=()=>document.body.setAttribute('data-h',Math.ceil(document.getElementById('pag').getBoundingClientRect().height));
medir();document.fonts.ready.then(medir);
</script>
"""

SVG_PLANTA = """
<svg viewBox="0 0 720 400" fill="none" stroke="#e8f4ff" stroke-width="2.5" font-family="DejaVu Sans Mono" font-size="14">
 <path d="M40 40H600V120H40Z M40 120H600V200H40Z M40 270H680V370H40Z"/>
 <path d="M0 202H720" stroke-dasharray="10 6"/>
 <path d="M430 40V120M515 40V120M430 120V200M515 120V200"/>
 <path d="M90 40l18-22h40l18 22" />
 <path d="M300 190h50M325 200V232H370V270" stroke="#ffd479" stroke-width="4"/>
 <path d="M317 204h16M317 214h16M317 224h16" stroke="#ffd479"/>
 <rect x="360" y="300" width="200" height="58" stroke="#7dffbf"/>
 <g fill="#e8f4ff" stroke="none">
  <text x="50" y="66">2º ANDAR — E-01 a E-06</text><text x="50" y="146">1º ANDAR — T-01 a T-06</text><text x="50" y="292">3º ANDAR (SUBSOLO) — ALA C-04</text>
  <text x="606" y="196">nível da rua</text><text x="176" y="28">claraboia (só E-01)</text>
  <text x="292" y="180" fill="#ffd479">T-04: alçapão</text><text x="384" y="240" fill="#ffd479">escada, corredor,</text><text x="384" y="258" fill="#ffd479">elevador industrial</text>
  <text x="398" y="334" fill="#7dffbf">SALA-CONTÊINER</text>
 </g>
</svg>
"""

SVG_FOTO_CASAL = """<svg viewBox="0 0 360 260"><rect width="360" height="260" fill="#cfe3ef"/><rect y="180" width="360" height="80" fill="#9fbe7c"/>
<circle cx="60" cy="110" r="46" fill="#6f9a5c"/><rect x="54" y="140" width="12" height="55" fill="#7a5a3c"/>
<circle cx="160" cy="100" r="26" fill="#caa183"/><path d="M122 200q4-70 38-70t38 70z" fill="#56687d"/><path d="M134 92q6-26 34-20q18 6 18 22q-24 2-52-2z" fill="#2c221d"/>
<circle cx="230" cy="112" r="24" fill="#e2b896"/><path d="M194 206q6-72 36-72t36 72z" fill="#b5544a"/><path d="M204 112q-6-40 28-40q32 2 26 46l-8 24q2-40-14-46q-14 14-32 16z" fill="#1d1614"/>
<path d="M220 118q10 9 20 0M150 107q10 8 20 0" stroke="#5a3a2a" stroke-width="2.5" fill="none"/></svg>"""

SVG_FOTO_FILHA = """<svg viewBox="0 0 360 260"><rect width="360" height="260" fill="#e9dcc6"/><rect x="230" y="30" width="96" height="80" fill="#bcd4e6" stroke="#8a6f52" stroke-width="6"/>
<circle cx="150" cy="86" r="32" fill="#caa183"/><path d="M96 260q4-130 54-134t54 134z" fill="#56687d"/><path d="M118 80q6-34 40-28q26 6 24 30q-30 2-64-2z" fill="#2c221d"/>
<circle cx="208" cy="140" r="25" fill="#e2b896"/><path d="M178 226q2-58 30-60t32 60z" fill="#e0662f"/><path d="M184 140q-4-34 26-34q28 2 24 36q-8-20-24-22q-12 12-26 20z" fill="#1d1614"/>
<path d="M198 148q10 8 20 0M140 94q10 7 20 0" stroke="#5a3a2a" stroke-width="2.5" fill="none"/>
<g fill="#3c8f4f"><ellipse cx="244" cy="198" rx="26" ry="22"/><circle cx="262" cy="172" r="15"/><path d="M224 204q-26 6-30-18q14 8 32 2z"/><path d="M234 178l7-12 7 11 7-11 5 13z"/></g><circle cx="267" cy="169" r="2.6" fill="#111"/></svg>"""

SVG_IMA = """<svg class="ima" viewBox="0 0 84 62"><path d="M6 38L76 8v46H6z" fill="#f6b93b" stroke="#a86f08" stroke-width="3"/><circle cx="34" cy="43" r="5" fill="#a86f08"/><circle cx="58" cy="34" r="7" fill="#a86f08"/><circle cx="62" cy="48" r="3.5" fill="#a86f08"/></svg>"""


def svg_cartao():
    barras = "".join(f"<rect x='{360 + i * 7}' y='268' width='{2 + (i * 5) % 4}' height='46'/>" for i in range(30))
    return f"""<svg class="cartao" viewBox="0 0 620 390" font-family="Liberation Sans">
<rect width="620" height="390" rx="26" fill="#f4f4f1"/><path d="M0 26Q0 0 26 0h568q26 0 26 26v70H0z" fill="#8c1d18"/>
<text x="34" y="52" fill="#fff" font-size="32" font-weight="bold" letter-spacing="9">ROXXON</text><text x="34" y="78" fill="#fff" font-size="12" letter-spacing="5">ENERGY CORPORATION</text>
<rect x="34" y="124" width="150" height="180" rx="10" fill="#c9ccd1"/><circle cx="109" cy="184" r="34" fill="#80858d"/><path d="M54 304q6-78 55-78t55 78z" fill="#80858d"/>
<text x="214" y="156" font-size="16" fill="#555">CREDENCIAL DE ACESSO</text><text x="214" y="212" font-size="52" font-weight="bold" fill="#8c1d18">NÍVEL 3</text>
<text x="214" y="244" font-size="20" fill="#222">DIRETORIA — ASTORIA-09</text><g fill="#111">{barras}</g><text x="34" y="350" font-size="13" fill="#777">RX-ACC-E06 · uso pessoal e intransferível</text></svg>"""


def fonte_mao():
    if not FONTE_MAO.exists():
        return ""
    dados = base64.b64encode(FONTE_MAO.read_bytes()).decode()
    return f"@font-face{{font-family:'Caveat';src:url(data:font/ttf;base64,{dados}) format('truetype');font-weight:400 700}}"


def pagina(estilo, linhas, rotulo):
    corpo = markdown(linhas)
    antes = ""
    if estilo in MARCA:
        antes = MARCA[estilo]
    if estilo in ("roxxon", "clinica", "oscorp") and rotulo:
        antes += f"<div class='carimbo'>{rotulo}</div>"
    if estilo == "clinica":
        corpo = corpo.replace("<p><em>Senhor Fromage:", "<p class='mao' style='font-size:25px;margin-top:14px;transform:rotate(-0.7deg)'><em>Senhor Fromage:")
    if estilo == "terminal":
        antes = f"<div class='barra'>ROXXON · {html.escape(rotulo)}</div>"
    if estilo == "intranet":
        antes = f"<div class='barra'><i></i><i></i><i></i><span>intranet.roxxon / astoria-09 / {html.escape(rotulo)}</span></div>"
    if estilo == "prancheta":
        antes = "<div class='clipe'></div>"
    if estilo == "planta":
        antes = SVG_PLANTA
    if estilo == "arquivo":
        antes = f"<div class='aba'>{html.escape(rotulo)}</div>"
    if estilo in ("carta", "carta-verde", "caderno"):
        corpo = f"<div class='mao'>{corpo}</div>"
    if estilo == "bilhete":
        antes, corpo = SVG_IMA, f"<div class='mao'>{corpo}</div>"
    if estilo == "postit":
        corpo = f"<div class='mao'>{markdown([l for l in linhas if not l.startswith('*Post-it')])}</div>"
    if estilo == "fotos":
        antes = (f"<div class='polas'><div class='pola'>{SVG_FOTO_CASAL}<div>no verso: quarto 404</div></div>"
                 f"<div class='pola'>{SVG_FOTO_FILHA}<div>sem legenda</div></div></div>")
        corpo = f"<div class='papel mao'>{corpo}</div>"
    if estilo == "cartao":
        antes, corpo = svg_cartao(), f"<div class='verso'>{corpo}</div>"
    if estilo == "tatico":
        antes = f"<div class='marca-tat'><b>OPERAÇÕES ESPECIAIS · TOCA DO RATO</b><small>{html.escape(rotulo)}</small></div>"
    if estilo == "arquivo-negro":
        antes = f"<div class='marca-neg'><b>ARQUIVO NEGRO · OSCORP / KINDRED</b><small>{html.escape(rotulo)}</small></div>"
    if estilo == "nexus-black":
        antes = f"<div class='marca-nx'><b>BLACK-SITE ASTORIA · ATIVO NX-01</b><small>{html.escape(rotulo)}</small></div>"
    if estilo == "blueprint":
        antes = f"<div class='marca-bp'><b>ENGENHARIA SUBTERRÂNEA · ASTORIA-09</b><small>{html.escape(rotulo)}</small></div>"
    return (f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'><style>{fonte_mao()}{BASE}{CSS[estilo]}</style>"
            f"<body><div id='pag'><div class='folha'>{antes}{corpo}</div></div>{JITTER}</body></html>")


# ---------------------------------------------------------------- render
def navegador():
    for nome in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
        if caminho := shutil.which(nome):
            return [caminho]
    for win_path in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(win_path).exists():
            return [win_path]
    if shutil.which("flatpak"):
        return ["flatpak", "run", f"--filesystem={BUILD}", f"--filesystem={SAIDA}", "com.google.Chrome"]
    sys.exit("Nenhum Chrome, Edge ou Chromium encontrado.")


PDF_SUBPASTAS = {
    "toc-ops-2240": "Sala S-00 (Observatório e Armaria)/Handouts PDF/TOC-OPS-2240 - Ordem Tática da Guarnição da Toca.pdf",
    "doc-rx-17": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/DOC-RX-17 - Arquivo Oscorp-Stacy Completo.pdf",
    "sub-15": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/OSC-GEN-NO-PRV-07 - Filiação e Tutela Stacy.pdf",
    "sub-16": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/OSC-MED-STC-01 - Prontuário Clínico Stacy.pdf",
    "osb-knd-00": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/OSB-KND-00 - Registro Clandestino Norman e Kindred.pdf",
    "carta-norman": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/Carta Manuscrita de Norman Osborn.pdf",
    "terminal-s01": "Zona S-01 (Oscorp-Stacy)/Handouts PDF/Terminal S-01 - Arquivo Mestre Oscorp-Stacy.pdf",
    "doc-rx-18": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/DOC-RX-18 - Prontuário Biométrico de Brie (NX-01).pdf",
    "nx-01-black": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/NX-01-BLACK - Dossiê Black-Site Brie.pdf",
    "monitor-s02": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/Monitor S-02 - Biotelemetria de Brie.pdf",
    "post-it": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/Post-it do Monitor (Ordem dos Selos e Queijo).pdf",
    "s02a": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-A - Ordem de Convocação Noturna.pdf",
    "s02b": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-B - Folha de Plantão do Interfone.pdf",
    "s02c": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-C - Laudo Neurológico da Mãe (UTI-404).pdf",
    "bilhete-nailao": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-D - Bilhete da Geladeira (Nǎilào).pdf",
    "s02e": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-E - Cartão de Krieger e Declaração.pdf",
    "s02f": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-F - Caderno de Cheese.pdf",
    "s02g": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-G - Carta a Nǎilào.pdf",
    "s02h": "Zona S-02 (Biotelemetria Brie)/Handouts PDF/S02-H - Carta para Brie.pdf",
    "doc-rx-19": "Zona S-03 (Engenharia Ramal B-00)/Handouts PDF/DOC-RX-19 - Engenharia de Carga e Banda R-616.pdf",
    "sub-eng-b00": "Zona S-03 (Engenharia Ramal B-00)/Handouts PDF/SUB-ENG-B00 - Esquemático Ramal B-00 e Alerta Térmico.pdf",
    "telemetria-s03": "Zona S-03 (Engenharia Ramal B-00)/Handouts PDF/Terminal S-03 - Telemetria Banda R-616 e Log Krieger.pdf",
}


def pasta_png(nota: str) -> Path:
    if nota.startswith(T):
        return SAIDA / "1º Andar"
    if nota.startswith(A2):
        return SAIDA / "2º Andar"
    return SAIDA / "3º Andar"


def gerar(chave):
    nota, secao, estilo, rotulo = HANDOUTS[chave]
    fonte = pagina(estilo, bloco_da_secao(RAIZ / nota, secao), rotulo)
    arquivo = BUILD / f"{chave}.html"
    arquivo.write_text(fonte, encoding="utf-8")
    largura = 640 if estilo in ("bilhete", "postit") else 900
    base = navegador() + ["--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                          "--hide-scrollbars", f"--user-data-dir={BUILD / ('perfil-' + chave)}",
                          f"--force-device-scale-factor={ESCALA}"]
    dom = subprocess.run(base + [f"--window-size={largura},900", "--virtual-time-budget=3000", "--dump-dom", arquivo.as_uri()],
                         capture_output=True, text=True, timeout=120).stdout
    altura = re.search(r'data-h="(\d+)"', dom)
    if not altura:
        raise RuntimeError("não consegui medir a página")
    png_dir = pasta_png(nota)
    png_dir.mkdir(parents=True, exist_ok=True)
    png = png_dir / f"h_{chave}.png"
    png.unlink(missing_ok=True)
    subprocess.run(base + [f"--window-size={largura},{altura.group(1)}", "--virtual-time-budget=3000", f"--screenshot={png}", arquivo.as_uri()],
                   capture_output=True, timeout=120)
    if not png.exists():
        raise RuntimeError("o navegador não gravou a imagem")
    pdf = SAIDA_PDF / PDF_SUBPASTAS.get(chave, f"{chave}.pdf")
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.unlink(missing_ok=True)
    subprocess.run(base + ["--virtual-time-budget=3000", "--print-to-pdf-no-header", f"--print-to-pdf={pdf}", arquivo.as_uri()],
                   capture_output=True, timeout=120)
    return f"{chave}: {largura}x{altura.group(1)} (+pdf)"


def main():
    chaves = sys.argv[1:] or list(HANDOUTS)
    if desconhecidas := [c for c in chaves if c not in HANDOUTS]:
        sys.exit(f"chaves desconhecidas: {desconhecidas}")
    SAIDA.mkdir(parents=True, exist_ok=True)
    SAIDA_PDF.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(exist_ok=True)

    def tentar(chave):
        try:
            return "ok    " + gerar(chave)
        except Exception as erro:  # um handout com problema não para os outros
            return f"FALHA {chave}: {erro}"

    with ThreadPoolExecutor(max_workers=4) as fila:
        resultados = list(fila.map(tentar, chaves))
    print("\n".join(resultados))
    shutil.rmtree(BUILD, ignore_errors=True)
    print(f"{sum(r.startswith('ok') for r in resultados)}/{len(chaves)} imagens em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
