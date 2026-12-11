#!/usr/bin/env python3
"""
audit_anti_chatbotese.py

Verificador determinístico (Linter/Auditor) e Sanitizador Automático (--fix)
para as diretrizes Anti-Chatbotese, sincronizado com o guia vivo da Wikipédia
(Wikipedia:Signs of AI writing - WP:AISIGNS) e com o padrão editorial PESQUISA SGSD.

 Melhorias de Performance e Precisão (v3.0):
- Zero limite de caracteres: processa arquivos de qualquer extensão em subsegundo.
- Context-Aware Linting:
  * Ignora travessões de células vazias em tabelas Markdown (| — | — |).
  * Ignora títulos originais de artigos/papers e URLs dentro da seção de Referências Bibliográficas.
  * Ignora blocos de código e blocos de fórmulas matemáticas ($$...$$).
- Motor de Auto-Correção Determinística (--fix / sanitize_text):
  * Substitui automaticamente vocabulário inflado e muletas retóricas em prosa.
  * Remove orações gerundistas opinativas de cauda (WP:SUPERFICIAL).
  * Converte excesso de travessões em parágrafos longos (>= 3 '—') para parênteses/vírgulas.
  * Normaliza citações adjacentes ([1][2] ou [1], [2] -> [1, 2]).
- Validador de Integridade de Citações SSOT: verifica correspondência entre [N] no corpo e na bibliografia.
"""

import argparse
import json
import re
import ssl
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

WIKIPEDIA_PAGE = "Wikipedia:Signs_of_AI_writing"
WIKIPEDIA_URL = "https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing"
WIKIPEDIA_API_URL = (
    "https://en.wikipedia.org/w/api.php"
    "?action=parse&page=Wikipedia:Signs_of_AI_writing&prop=wikitext&format=json"
)
CACHE_PATH = Path(__file__).resolve().parent.parent / "references" / "wp_aisigns_live.json"

# 1. Vocabulário Banido (Regex case-insensitive com limites de palavra - PT & EN | WP:AIVOCAB, WP:AIPUFFERY, WP:AILEGACY)
BANNED_VOCABULARY: List[Tuple[str, str, str]] = [
    (
        r"\bmergulh(ar|amos|ando|a|ou|e|em)\b|\bmergulho\s+profundo\b|\bdelv(e|es|ed|ing)\b|\bdeep\s+dive\b",
        "Verbo/expressão banida de IA ('mergulhar / delve / deep dive' - WP:AIVOCAB)",
        "Use verbos diretos e técnicos: analisar, dissecar, examinar, especificar, implementar.",
    ),
    (
        r"\btapeçarias?\b|\btapestr(y|ies)\b",
        "Metáfora banida ('tapeçaria / tapestry' - WP:AIVOCAB)",
        "Descreva a arquitetura, topologia ou conjunto de componentes de forma literal.",
    ),
    (
        r"\bfar(ol|óis)\s+de\s+(inovaç|esperanç|excelênc|transformaç|mudanç|lideranç)|\bbeacons?\s+of\b",
        "Metáfora banida ('farol de... / beacon of' - WP:AIVOCAB)",
        "Aponte o indicador concreto, referência técnica ou resultado mensurável.",
    ),
    (
        r"\b([ée]|serve\s+como|ergue-se\s+como|stands?\s+as|serves?\s+as)\s+(um\s+|an?\s+|enduring\s+)?testamento\s+(de|da|do|para)\b|\bcomo\s+um\s+testamento\s+d|\b(is|stands\s+as|serves\s+as)\s+a\s+(testament|reminder)\s+to\b|\benduring\s+testament\b",
        "Calque banido ('testamento de... / stands as a testament to' - WP:AILEGACY)",
        "Use 'comprova', 'evidencia empiricamente' ou apresente o dado direto.",
    ),
    (
        r"\b(crucial|cruciais|pivotal|pivotais|primordial|primordiais|paramount)\b",
        "Adjetivo inflado de IA ('crucial/pivotal/primordial/paramount' - WP:AIVOCAB)",
        "Substitua pela consequência técnica exata (ex.: 'determinante', 'estruturante', 'bloqueante').",
    ),
    (
        r"\b(desempenha(m|ndo|r)?|exerce(m|ndo|r)?|plays?|played|playing)\s+(um\s+|a\s+)?(papel|momento|role|moment)\s+(fundamental|crucial|chave|essencial|vital|primordial|pivotal|key|significant)\b|\bmarking\s+a\s+pivotal\s+moment\b",
        "Clichê de relevância inflada ('desempenha um papel fundamental / plays a pivotal role' - WP:AILEGACY)",
        "Especifique a função exata do módulo, evento ou protocolo no sistema.",
    ),
    (
        r"\b[ée]\s+(fundamental|essencial|importante|crucial)\s+(ressaltar|notar|lembrar|compreender|entender|destacar|frisar|sublinhar)\b|\bit\s+is\s+(important|crucial|essential|worth)\s+(to\s+note|noting|to\s+remember|to\s+highlight)\b",
        "Muleta retórica de IA ('é fundamental/importante ressaltar / it is important to note' - WP:AIDISCLAIMER)",
        "Remova o preâmbulo e inicie a frase diretamente pelo fato técnico.",
    ),
    (
        r"\bcenários?\s+em\s+constante\s+(transformação|evolução|mudança|mutação)\b|\bpaisagen?s?\s+em\s+(mutação|evolução)\b|\bno\s+mundo\s+dinâmico\s+de\s+hoje\b|\bevolving\s+landscape\b|\bchanging\s+landscape\b",
        "Abertura vazia de IA ('cenário em constante transformação / evolving landscape' - WP:AILEGACY)",
        "Contextualize com o problema de engenharia específico ou estado atual da arquitetura.",
    ),
    (
        r"\b(no|ao)\s+final\s+do\s+dia\b|\bat\s+the\s+end\s+of\s+the\s+day\b",
        "Calque anglicista banido ('no/ao final do dia')",
        "Use 'em produção', 'no balanço operacional' ou vá direto à conclusão.",
    ),
    (
        r"\b(abrir\s+portas\s+para|explorar\s+novos\s+horizontes|desbloquear\s+(todo\s+o\s+)?potencial|divisor\s+de\s+águas|watershed\s+moment|key\s+turning\s+point|marca\s+indelével|indelible\s+mark|profundamente\s+enraizado|deeply\s+rooted)\b",
        "Clichê de impacto inflado (WP:AILEGACY / WP:AIPUFFERY)",
        "Explicite o ganho mensurável de throughput, latência, custo ou governança.",
    ),
    (
        r"\b(em\s+suma|em\s+resumo,\s+podemos\s+dizer|como\s+sabemos,|neste\s+artigo\s+exploraremos|neste\s+estudo\s+vamos\s+explorar|in\s+summary,|in\s+conclusion,)\b",
        "Transição escolar/chatbot ('em suma / in conclusion / como sabemos' - WP:INCONCLUSION)",
        "Elimine conectivos escolares; encerre ou inicie com a tese técnica direta.",
    ),
    (
        r"\b(código\s+de\s+vestimenta\s+tática|veículos?\s+de\s+extração|distintivos?\s+de\s+campo|virtudes?\s+táticas?|vícios?\s+operacionais?)\b",
        "Jargão pseudo-tático artificial de IA",
        "Use terminologia autêntica do domínio em questão.",
    ),
    (
        r"\b(intricacies|meticulously|meticuloso|meticulosamente|vibrant|vibrante|boasts\s+a|ostenta\s+um|nestled\s+in|no\s+coração\s+d[eo]|in\s+the\s+heart\s+of|diverse\s+array\s+of)\b",
        "Adjetivação promocional/puffery de IA (WP:AIPUFFERY / WP:AIVOCAB)",
        "Substitua por descrição técnica objetiva e dados quantificáveis.",
    ),
]

# 2. Estruturas Sintáticas Banidas (WP:AIPARALLEL, WP:AINOCOPULA, WP:SUPERFICIAL, WP:AIWEASEL, WP:FACESCHALLENGES)
BANNED_SYNTAX: List[Tuple[str, str, str]] = [
    (
        r"\bnão\s+se\s+trata\s+(apenas|somente|só|unicamente)\s+de\s+[^.;?!]+,\s*(mas\s+(sim\s+)?de|trata-se\s+de|e\s+sim\s+de)\b|\bit'?s\s+not\s+(just|merely|only)\s+[^.;?!]+,\s*it'?s\b",
        "Paralelismo negativo / Falsa antítese ('Não se trata apenas de A, trata-se de B' - WP:AIPARALLEL)",
        "Expresse a relação ou contraste diretamente sem fórmula dramática.",
    ),
    (
        r"\bnão\s+[ée]\s+(apenas|somente|só)\s+[^.;?!]{3,45},\s*[ée]\s+[^.;?!]{3,60}|\bnot\s+(just|only|merely)\s+[^.;?!]{3,45},\s*but\s+(also\s+|rather\s+)?[^.;?!]{3,60}",
        "Paralelismo negativo ('Não é apenas X, é Y / Not just X, but Y' - WP:AIPARALLEL)",
        "Afirme diretamente o que o sistema/conceito faz e qual seu mecanismo.",
    ),
    (
        r"\b(mais\s+do\s+que|longe\s+de\s+ser)\s+(um|uma|simples|mero|mera|apenas)\s+[^.;?!]{3,45},\s*([ée]|representa|trata-se)\b|\b(more\s+than\s+just|far\s+from\s+being\s+merely)\s+[^.;?!]{3,45},\s*it\s+(is|represents)\b",
        "Falsa antítese ('Mais do que A, é B / Far from being X, it represents Y' - WP:AIPARALLEL)",
        "Substitua por definição técnica direta.",
    ),
    (
        r"\b(mas\s+lembre-se\s*(de\s+que|:)?|no\s+entanto,\s+[ée]\s+importante\s+(notar|lembrar|ressaltar|destacar)\s+que|vale\s+(lembrar|ressaltar|destacar)\s+que)\b",
        "Freio preventivo de IA ('mas lembre-se / vale ressaltar que' - WP:AIDISCLAIMER)",
        "Integre a restrição técnica ou limite operacional diretamente ao argumento.",
    ),
    (
        r"\b(o\s+futuro\s+da\s+humanidade|a\s+verdadeira\s+essência\s+d[eo]|o\s+que\s+isso\s+nos\s+ensina\s+sobre\s+a\s+vida|uma\s+jornada\s+fascinante\s+rumo\s+ao\s+futuro)\b",
        "Fechamento em epifania moralizante (WP:INCONCLUSION)",
        "Feche com diretriz arquitetural, métrica de impacto ou ação prática.",
    ),
    (
        r"^#{1,4}\s+.*(\bA\s+Arte\s+d[eo]\b|\bAlém\s+do\s+Básico\b|\bDesvendando\s+o\s+Poder\b|\bO\s+Guia\s+Definitivo\b|\bEm\s+Perspectiva:|\bDesafios\s+e\s+Perspectivas\s+Futuras\b|\bChallenges\s+and\s+Future\s+Outlook\b)",
        "Título com clichê de IA (WP:FACESCHALLENGES / WP:AITITLECASE)",
        "Use títulos descritivos, técnicos e diretos.",
    ),
    (
        r",\s*(destacando|sublinhando|evidenciando|ressaltando|simbolizando|refletindo|fomentando|highlighting|underscoring|emphasizing|symbolizing|fostering)\s+(assim\s+)?(a\s+sua|sua|o\s+seu|seu|a\s+|o\s+|its\s+|the\s+)(importância|relevância|papel|legado|impacto|compromisso|importance|significance|role|legacy|impact|commitment)\b",
        "Oração gerundista superficial de cauda (Trailing Participle Clause - WP:SUPERFICIAL)",
        "Remova o gerúndio opinativo final; encerre a frase no dado factual ou especifique a consequência mensurável.",
    ),
    (
        r"\b(detém\s+a\s+distinção\s+de\s+ser|holds\s+the\s+distinction\s+of\s+being|serve\s+como\s+um\s+lembrete\s+de\s+que|serves\s+as\s+a\s+testament)\b",
        "Fuga artificial de cópula ('é/são' substituído por circunlóquio - WP:AINOCOPULA)",
        "Use verbos diretos ('é', 'constitui', 'opera').",
    ),
    (
        r"\b(apesar\s+d(esses|e\s+seus)\s+desafios|despite\s+(these\s+challenges|its\s+challenges),\s*[^.;?!]+continues\s+to)\b",
        "Fórmula de transição enlatada ('Apesar desses desafios...' - WP:FACESCHALLENGES)",
        "Explicite o trade-off técnico diretamente sem clichê de superação.",
    ),
    (
        r"\b(com\s+certeza!|você\s+tem\s+toda\s+(a\s+)?razão!|espero\s+que\s+isso\s+ajude|certainly!|you'?re\s+absolutely\s+right!|i\s+hope\s+this\s+helps|as\s+an\s+ai\s+language\s+model)\b",
        "Artefato conversacional de chatbot (WP:CERTAINLY / WP:COLLABCOMM)",
        "Remova imediatamente qualquer metalinguagem conversacional.",
    ),
]

# 3. Emojis Decorativos Banidos (WP:AIEMOJI)
BANNED_EMOJIS_PATTERN = re.compile(r"[🚀✨🔍🌐🔒🎯🌟🔥💥🙌🤖]")

# Pré-compilação dos padrões para execução ultra-rápida
COMPILED_VOCAB = [(re.compile(p, re.IGNORECASE), r_name, sug) for p, r_name, sug in BANNED_VOCABULARY]
COMPILED_SYNTAX = [(re.compile(p, re.IGNORECASE), r_name, sug) for p, r_name, sug in BANNED_SYNTAX]

URL_STRIP_RE = re.compile(r"https?://[^\s)>\]\"']+")
REF_HEADING_RE = re.compile(
    r"^#{1,3}\s+(?:\d+\.?\s*)?(?:Referências|Bibliografia|Fontes\s+Verificadas|Acervo\s+Bibliográfico|Lista\s+Completa\s+de\s+Fontes)",
    re.IGNORECASE,
)
REF_LINE_RE = re.compile(
    r"^(?:[-*•●]\s*)?(?:\*\*)?\[\d+\](?:\*\*)?\s+|^(?:[-*•●]\s+)\*?(?:Ano|Publicação|Link|Disponível\s+em|URL|DOI):?\*?",
    re.IGNORECASE,
)


def _preserve_case(match_text: str, replacement: str) -> str:
    if not match_text or not replacement:
        return replacement
    if match_text[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _capitalize_after_removal(match: re.Match) -> str:
    nxt = match.group("next") if "next" in match.groupdict() else ""
    return nxt.upper() if nxt else ""


# Regras determinísticas de auto-correção (--fix)
AUTO_FIX_RULES: List[Tuple[re.Pattern, Any, str]] = [
    # Remoção de muletas introdutórias ("É importante ressaltar que X" -> "X")
    (
        re.compile(
            r"\b[Éé]\s+(?:fundamental|essencial|importante|crucial)\s+(?:ressaltar|notar|lembrar|compreender|entender|destacar|frisar|sublinhar)\s+que\s+(?P<next>[a-záàâãéêíóôõúç])",
        ),
        _capitalize_after_removal,
        "Remoção de muleta introdutória ('É importante ressaltar que...')",
    ),
    (
        re.compile(
            r"\b(?:No\s+entanto,\s+[ée]\s+importante\s+(?:notar|lembrar|ressaltar|destacar)\s+que|Vale\s+(?:lembrar|ressaltar|destacar)\s+que)\s+(?P<next>[a-záàâãéêíóôõúç])",
        ),
        lambda m: f"Contudo, {m.group('next')}",
        "Substituição de freio preventivo por conectivo direto ('Contudo, ...')",
    ),
    (
        re.compile(
            r"\b(?:Em\s+suma|Em\s+resumo,\s+podemos\s+dizer\s+que|Como\s+sabemos),\s+(?P<next>[a-záàâãéêíóôõúç])",
        ),
        _capitalize_after_removal,
        "Remoção de transição escolar ('Em suma, ...')",
    ),
    # Orações gerundistas opinativas de cauda (WP:SUPERFICIAL)
    (
        re.compile(
            r",\s*(?:destacando|sublinhando|evidenciando|ressaltando|simbolizando|refletindo|fomentando|highlighting|underscoring|emphasizing|symbolizing|fostering)\s+(?:assim\s+)?(?:a\s+sua|sua|o\s+seu|seu|a\s+|o\s+|its\s+|the\s+)(?:importância|relevância|papel|legado|impacto|compromisso|importance|significance|role|legacy|impact|commitment)[^.;?!]*(?=[.;?!])",
            re.IGNORECASE,
        ),
        "",
        "Remoção de oração gerundista superficial de cauda (WP:SUPERFICIAL)",
    ),
    # Falsa antítese ("Não se trata apenas de A, trata-se de B" -> "Além de A, abrange B")
    (
        re.compile(
            r"\b(?P<n>Não|não)\s+se\s+trata\s+(?:apenas|somente|só|unicamente)\s+de\s+(?P<a>[^,;?!]+),\s*(?:mas\s+(?:sim\s+)?de|trata-se\s+de|e\s+sim\s+de)\s+",
        ),
        lambda m: f"{'Além' if m.group('n')[0].isupper() else 'além'} de {m.group('a')}, compreende ",
        "Reescrita direta de paralelismo negativo (WP:AIPARALLEL)",
    ),
    # Clichês de relevância
    (
        re.compile(
            r"\b(?P<v>desempenha|exerce)(?P<pl>m)?\s+um\s+papel\s+(?:fundamental|crucial|chave|essencial|vital|primordial|pivotal)\b",
            re.IGNORECASE,
        ),
        lambda m: _preserve_case(m.group(0), f"atua{'m' if m.group('pl') else ''} diretamente"),
        "Substituição de 'desempenha um papel fundamental' por 'atua diretamente'",
    ),
    # Vocabulário inflado direto
    (
        re.compile(r"\bmergulhar\s+(?P<prep>em|no|na|nos|nas)\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), f"examinar {m.group('prep')}"),
        "Substituição de 'mergulhar em' por 'examinar'",
    ),
    (
        re.compile(r"\bmergulho\s+profundo\b|\bdeep\s+dive\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "análise exaustiva"),
        "Substituição de 'mergulho profundo / deep dive' por 'análise exaustiva'",
    ),
    (
        re.compile(r"\bprimordiais\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "estruturantes"),
        "Substituição de 'primordiais' por 'estruturantes'",
    ),
    (
        re.compile(r"\bprimordial\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "estruturante"),
        "Substituição de 'primordial' por 'estruturante'",
    ),
    (
        re.compile(r"\bcruciais\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "determinantes"),
        "Substituição de 'cruciais' por 'determinantes'",
    ),
    (
        re.compile(r"\bcrucial\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "determinante"),
        "Substituição de 'crucial' por 'determinante'",
    ),
    (
        re.compile(r"\bpivotais\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "centrais"),
        "Substituição de 'pivotais' por 'centrais'",
    ),
    (
        re.compile(r"\bpivotal\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "central"),
        "Substituição de 'pivotal' por 'central'",
    ),
    (
        re.compile(r"\bparamount\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "prioritário"),
        "Substituição de 'paramount' por 'prioritário'",
    ),
    (
        re.compile(r"\b(?:no|ao)\s+final\s+do\s+dia\b|\bat\s+the\s+end\s+of\s+the\s+day\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "no balanço operacional"),
        "Substituição de 'no final do dia' por 'no balanço operacional'",
    ),
    (
        re.compile(r"\bdivisor\s+de\s+águas\b|\bwatershed\s+moment\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "ponto de inflexão técnica"),
        "Substituição de 'divisor de águas' por 'ponto de inflexão técnica'",
    ),
    (
        re.compile(
            r"\bcenários?\s+em\s+constante\s+(?:transformação|evolução|mudança|mutação)\b|\bpaisagen?s?\s+em\s+(?:mutação|evolução)\b|\bno\s+mundo\s+dinâmico\s+de\s+hoje\b",
            re.IGNORECASE,
        ),
        lambda m: _preserve_case(m.group(0), "ecossistema operacional contemporâneo"),
        "Substituição de clichê de abertura por 'ecossistema operacional contemporâneo'",
    ),
    (
        re.compile(r"\bmeticulosamente\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "sistematicamente"),
        "Substituição de 'meticulosamente' por 'sistematicamente'",
    ),
    (
        re.compile(r"\bmeticuloso\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "rigoroso"),
        "Substituição de 'meticuloso' por 'rigoroso'",
    ),
    (
        re.compile(r"\bno\s+coração\s+d(?P<art>[eo]s?)\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), f"no núcleo d{m.group('art')}"),
        "Substituição de 'no coração de' por 'no núcleo de'",
    ),
    (
        re.compile(r"\bdetém\s+a\s+distinção\s+de\s+ser\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "constitui"),
        "Substituição de circunlóquio de cópula por 'constitui'",
    ),
    (
        re.compile(r"\bapesar\s+d(?:esses|e\s+seus)\s+desafios\b", re.IGNORECASE),
        lambda m: _preserve_case(m.group(0), "diante dessas restrições operacionais"),
        "Substituição de 'apesar desses desafios' por 'diante dessas restrições operacionais'",
    ),
]


def normalize_collective_citations(line: str) -> str:
    """
    Funde citações adjacentes como [1][2] ou [1], [2] ou [1] [2] na notação
    coletiva canônica PESQUISA SGSD: [1, 2].
    """
    pattern = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\](?:\s*[,;]?\s*\[(\d+(?:\s*,\s*\d+)*)\])+")

    def _merge(match: re.Match) -> str:
        full = match.group(0)
        nums = re.findall(r"\d+", full)
        seen: List[str] = []
        for n in nums:
            if n not in seen:
                seen.append(n)
        return "[" + ", ".join(seen) + "]"

    return pattern.sub(_merge, line)


def _fix_excess_em_dashes_in_line(line: str) -> Tuple[str, int]:
    """
    Se uma linha de prosa (fora de tabela) possuir >= 3 travessões ('—'),
    converte incisos parentéticos ' — trecho — ' em ' (trecho) ' ou ', trecho, '
    até que a linha tenha no máximo 2 travessões.
    """
    if line.strip().startswith("|") or line.count("—") < 3:
        return line, 0

    fixes = 0
    # 1. Converter pares ' — inciso — ' em ' (inciso) '
    paired_re = re.compile(r"\s+—\s+([^—\n]{3,180}?)\s+—(?=[,.;:?!]|\s)")
    while line.count("—") >= 3:
        new_line, count = paired_re.subn(r" (\1)", line, count=1)
        if count == 0:
            break
        line = new_line
        fixes += count

    # 2. Se ainda restarem >= 3 travessões isolados, substituir os excedentes por '; ' ou ': '
    while line.count("—") >= 3:
        line = line.replace(" — ", ": ", 1)
        fixes += 1
        if " — " not in line and line.count("—") >= 3:
            line = line.replace("—", ", ", 1)

    return line, fixes


def sanitize_text(text: str, normalize_citations: bool = True) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Aplica higienização automática determinística sobre o texto Markdown,
    preservando integralmente blocos de código, tabelas, URLs e títulos na bibliografia.
    Jamais trunca ou limita caracteres do documento.
    """
    lines = text.splitlines()
    out_lines: List[str] = []
    applied_fixes: List[Dict[str, Any]] = []

    in_code_block = False
    in_refs_section = False

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            out_lines.append(raw_line)
            continue

        if in_code_block:
            out_lines.append(raw_line)
            continue

        if REF_HEADING_RE.match(stripped):
            in_refs_section = True
            out_lines.append(raw_line)
            continue
        elif stripped.startswith("# ") or (
            stripped.startswith("## ") and not REF_HEADING_RE.match(stripped) and not in_refs_section
        ):
            in_refs_section = False

        # Não alterar linhas de referências bibliográficas (preservar títulos originais de papers e URLs)
        if in_refs_section or REF_LINE_RE.match(stripped):
            out_lines.append(raw_line)
            continue

        line = raw_line

        # Remover emojis decorativos proibidos
        if BANNED_EMOJIS_PATTERN.search(line):
            line = BANNED_EMOJIS_PATTERN.sub("", line)
            applied_fixes.append({"line": idx, "action": "Remoção de emoji decorativo proibido (WP:AIEMOJI)"})

        # Proteger URLs inline antes de aplicar substituições de vocabulário
        urls_saved: List[str] = []

        def _stash_url(m: re.Match) -> str:
            urls_saved.append(m.group(0))
            return f"__URL_PLACEHOLDER_{len(urls_saved) - 1}__"

        line_protected = URL_STRIP_RE.sub(_stash_url, line)

        # Aplicar regras determinísticas de vocabulário e sintaxe
        for pattern, repl, desc in AUTO_FIX_RULES:
            if pattern.search(line_protected):
                line_protected = pattern.sub(repl, line_protected)
                applied_fixes.append({"line": idx, "action": desc})

        # Restaurar URLs originais
        for u_idx, u_val in enumerate(urls_saved):
            line_protected = line_protected.replace(f"__URL_PLACEHOLDER_{u_idx}__", u_val)

        line = line_protected

        # Corrigir excesso de travessões (>= 3) em linhas de prosa (fora de tabelas)
        if not stripped.startswith("|") and line.count("—") >= 3:
            line, dash_fixes = _fix_excess_em_dashes_in_line(line)
            if dash_fixes > 0:
                applied_fixes.append(
                    {"line": idx, "action": f"Redução de travessões múltiplos na linha ({dash_fixes} ajuste(s))"}
                )

        # Normalizar citações coletivas [1][2] -> [1, 2]
        if normalize_citations and "[" in line:
            norm_line = normalize_collective_citations(line)
            if norm_line != line:
                line = norm_line
                applied_fixes.append({"line": idx, "action": "Fusão de citações adjacentes em citação coletiva [N, M]"})

        out_lines.append(line)

    trailing_newline = "\n" if text.endswith("\n") else ""
    return "\n".join(out_lines) + trailing_newline, applied_fixes


def sync_from_wikipedia(cache_file: Path = CACHE_PATH) -> Dict[str, Any]:
    """
    Sincroniza em tempo real as listas 'Words to watch' e seções do guia
    Wikipedia:Signs_of_AI_writing (WP:AISIGNS) via MediaWiki API.
    """
    wikitext = ""
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(
            WIKIPEDIA_API_URL,
            headers={"User-Agent": "AntiChatboteseAuditor/3.0 (https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)"},
        )
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            wikitext = data.get("parse", {}).get("wikitext", {}).get("*", "")
    except Exception:
        proc = subprocess.run(
            ["curl", "-s", "-A", "AntiChatboteseAuditor/3.0", WIKIPEDIA_API_URL],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            data = json.loads(proc.stdout)
            wikitext = data.get("parse", {}).get("wikitext", {}).get("*", "")

    if not wikitext:
        raise RuntimeError("Não foi possível obter o wikitext de Wikipedia:Signs_of_AI_writing.")

    sections: List[str] = []
    for m in re.finditer(r"^==+\s*([^=]+?)\s*==+", wikitext, flags=re.MULTILINE):
        sec_title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        sections.append(sec_title)

    words_to_watch: List[str] = []
    for line in wikitext.splitlines():
        if "Words to watch" in line:
            extracted = re.findall(r"''([^']+?)''", line)
            for item in extracted:
                cleaned = re.sub(r"<[^>]+>|\{\{.*?\}\}", "", item).strip(" ,.;:")
                if cleaned and len(cleaned) >= 3 and cleaned not in words_to_watch:
                    words_to_watch.append(cleaned)

    shortcuts: List[str] = []
    for m in re.finditer(r"\{\{[Ss]hortcut\|([^}]+)\}\}", wikitext):
        for sc in m.group(1).split("|"):
            sc = sc.strip()
            if sc.startswith("WP:") and sc not in shortcuts:
                shortcuts.append(sc)

    payload = {
        "source_page": WIKIPEDIA_PAGE,
        "source_url": WIKIPEDIA_URL,
        "synced_at_utc": datetime.now(timezone.utc).isoformat(),
        "wikitext_chars": len(wikitext),
        "shortcuts": shortcuts,
        "sections": sections,
        "words_to_watch": words_to_watch,
    }

    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def audit_text(text: str, check_density: bool = True) -> Dict[str, Any]:
    """Executa auditoria completa sobre um texto e retorna relatório estruturado com validação SSOT."""
    lines = text.splitlines()
    violations: List[Dict[str, Any]] = []
    in_code_block = False
    in_math_block = False
    in_banned_examples_block = False
    in_refs_section = False

    bullet_count = 0
    short_bullet_count = 0
    em_dash_count = 0
    table_count = 0
    callout_count = 0

    body_citations: Set[int] = set()
    ref_definitions: Set[int] = set()

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 2:
            continue
        if stripped == "$$":
            in_math_block = not in_math_block
            continue
        if in_math_block:
            continue

        # Detectar seção de Referências Bibliográficas
        if REF_HEADING_RE.match(stripped):
            in_refs_section = True
            continue

        # Contabilizar callouts e tabelas
        if re.match(r"^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", stripped, re.I):
            callout_count += 1
        if stripped.startswith("|") and stripped.endswith("|") and re.match(r"^\|\s*[:\-]+", stripped):
            table_count += 1

        # Se estiver na seção de referências ou for uma linha de referência bibliográfica:
        # Extrair números [N] definidos e pular checagem de vocabulário/bullets em títulos de terceiros
        if in_refs_section or REF_LINE_RE.match(stripped):
            for m_ref in re.finditer(r"\[(\d+)\]", stripped):
                ref_definitions.add(int(m_ref.group(1)))
            continue

        # Extrair citações [N, M] usadas no corpo
        for m_cit in re.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\]", stripped):
            for n_str in re.findall(r"\d+", m_cit.group(1)):
                body_citations.add(int(n_str))

        # Detectar início de bloco de exemplos banidos (documentação de regras)
        if any(
            marker in stripped.lower()
            for marker in [
                "padrões terminantemente proibidos",
                "não utilize expressões como",
                "proibido usar",
                "proibido utilizar",
                "proibido terminar",
                "proibido criar",
                "proibido encerrar",
                "proibido substituir",
                "proibido quebrar",
                "nunca use",
                "termos banidos",
                "vocabulário banido",
                "estruturas sintáticas banidas",
                "falsa antítese",
                "evite padrões como",
                "evite listas simétricas",
                "evite trocadilhos",
                "jargões",
                "words to watch",
                "wp:aisigns",
                "exemplos banidos",
                "equivalentes banidos",
                "- banido:",
            ]
        ):
            in_banned_examples_block = True
            continue

        if stripped.startswith("# ") or stripped.startswith("## ") or stripped.startswith("---"):
            in_banned_examples_block = False

        if in_banned_examples_block:
            if re.match(r"^[-*•]\s*(\*\"|\"\*|\"|`|\*).*(\*\"|\"\*|\"|`|\*)", stripped):
                continue
            if stripped.startswith("- **") or stripped.startswith("* **") or stripped.lower().startswith("- banido:"):
                continue
            if any(k in stripped.lower() for k in ["proibido", "banid", "evite", "nunca use", "artefatos conversacionais"]):
                continue

        is_table_row = stripped.startswith("|") and stripped.endswith("|")

        # Contagem de travessões (WP:AIDASH) — ignora células vazias '—' dentro de tabelas Markdown
        if not is_table_row:
            line_em_dashes = raw_line.count("—")
            em_dash_count += line_em_dashes
            if line_em_dashes >= 3:
                violations.append(
                    {
                        "line": idx,
                        "category": "formatting",
                        "rule": "Excesso de travessões na mesma linha (>= 3 '—' | WP:AIDASH)",
                        "match": "—",
                        "context": stripped[:140],
                        "suggestion": "Substitua travessões múltiplos por vírgulas, parênteses ou dois-pontos (ou execute com --fix).",
                    }
                )

        # Remover URLs da linha apenas para fins de avaliação lexical (evita flagar slugs de URLs)
        line_without_urls = URL_STRIP_RE.sub("", raw_line)

        # 1. Vocabulário Banido
        for compiled_pat, rule_name, suggestion in COMPILED_VOCAB:
            for match in compiled_pat.finditer(line_without_urls):
                violations.append(
                    {
                        "line": idx,
                        "category": "vocabulary",
                        "rule": rule_name,
                        "match": match.group(0),
                        "context": stripped[:140],
                        "suggestion": suggestion,
                    }
                )

        # 2. Sintaxe Banida
        for compiled_pat, rule_name, suggestion in COMPILED_SYNTAX:
            for match in compiled_pat.finditer(line_without_urls):
                violations.append(
                    {
                        "line": idx,
                        "category": "syntax",
                        "rule": rule_name,
                        "match": match.group(0),
                        "context": stripped[:140],
                        "suggestion": suggestion,
                    }
                )

        # 3. Emojis Decorativos
        for match in BANNED_EMOJIS_PATTERN.finditer(raw_line):
            violations.append(
                {
                    "line": idx,
                    "category": "formatting",
                    "rule": "Emoji decorativo proibido (WP:AIEMOJI)",
                    "match": match.group(0),
                    "context": stripped[:140],
                    "suggestion": "Remova emojis decorativos. Em documentos SGSD, apenas 📌, ⚠️ e 💡 são permitidos dentro de callouts.",
                }
            )

        # 4. Bullets telegráficos (menos de 6 palavras fora de tabelas/links/subtítulos - WP:AILIST)
        if check_density and re.match(r"^[-*•]\s+", stripped):
            bullet_count += 1
            content_after_bullet = re.sub(r"^[-*•]\s+", "", stripped)
            # Ignorar links, código ou cabeçalhos de agrupamento seguidos de subitens
            if (
                not content_after_bullet.startswith("[")
                and not content_after_bullet.startswith("`")
                and not re.match(r"^\*\*[^*]+:\*\*$", content_after_bullet)
            ):
                words = content_after_bullet.split()
                if 0 < len(words) < 6:
                    short_bullet_count += 1
                    violations.append(
                        {
                            "line": idx,
                            "category": "density",
                            "rule": "Bullet point telegráfico (< 6 palavras | WP:AILIST)",
                            "match": stripped,
                            "context": stripped,
                            "suggestion": "Proibido usar bullets ocos de 3 a 5 palavras. Converta em prosa corrida ou expanda com prefixo em negrito e fundamentação analítica.",
                        }
                    )

    citations_found = len(re.findall(r"\[\d+(?:\s*,\s*\d+)*\]", text))
    metrics_found = len(
        re.findall(
            r"\b\d+(?:[.,]\d+)?\s*(?:%|ms|s|GB|MB|TB|KB|tokens|k\s*tokens|M\s*tokens|x|bps|req/s|USD|\$|R\$|dpi|h|horas|dias|meses|anos)\b",
            text,
            flags=re.IGNORECASE,
        )
    )
    word_count = len(text.split())

    missing_refs = sorted(body_citations - ref_definitions) if ref_definitions else []
    unused_refs = sorted(ref_definitions - body_citations) if ref_definitions else []

    return {
        "passed": len(violations) == 0,
        "violation_count": len(violations),
        "violations": violations,
        "metrics": {
            "word_count": word_count,
            "char_count": len(text),
            "line_count": len(lines),
            "citations_count": citations_found,
            "unique_cited_sources": len(body_citations),
            "bibliography_entries": len(ref_definitions),
            "missing_bibliography_ entries": missing_refs,
            "unused_bibliography_entries": unused_refs,
            "quantitative_metrics_count": metrics_found,
            "table_count": table_count,
            "callout_count": callout_count,
            "bullet_count": bullet_count,
            "short_bullet_count": short_bullet_count,
            "em_dash_count": em_dash_count,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audita e higieniza (--fix) arquivos contra vícios de IA (WP:AISIGNS / Anti-Chatbotese) e regras PESQUISA SGSD."
    )
    parser.add_argument("files", nargs="*", help="Caminhos dos arquivos para auditar.")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Aplica auto-correção determinística (vocabulário banido, muletas, excesso de travessões e fusão de citações) in-place antes de auditar.",
    )
    parser.add_argument("--json", action="store_true", help="Retorna saída em formato JSON.")
    parser.add_argument(
        "--no-density",
        action="store_true",
        help="Desativa verificação de bullets telegráficos (avalia apenas vocabulário/sintaxe/emojis).",
    )
    parser.add_argument(
        "--sync-wikipedia",
        action="store_true",
        help="Sincroniza a base viva diretamente de https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing.",
    )
    args = parser.parse_args()

    if args.sync_wikipedia:
        payload = sync_from_wikipedia()
        print(
            f"[OK] Sincronizado com {payload['source_url']} em {payload['synced_at_utc']}\n"
            f"     Atalhos WP: {len(payload['shortcuts'])} | Seções: {len(payload['sections'])} | "
            f"Termos 'Words to watch': {len(payload['words_to_watch'])}\n"
            f"     Cache salvo em: {CACHE_PATH}"
        )
        if not args.files:
            return 0

    if not args.files:
        parser.print_help()
        return 1

    overall_passed = True
    results: Dict[str, Any] = {}

    for file_path_str in args.files:
        path = Path(file_path_str).expanduser().resolve()
        if not path.exists():
            print(f"[ERRO] Arquivo não encontrado: {path}", file=sys.stderr)
            overall_passed = False
            continue

        content = path.read_text(encoding="utf-8", errors="replace")
        fixes_applied: List[Dict[str, Any]] = []
        if args.fix:
            content, fixes_applied = sanitize_text(content, normalize_citations=True)
            if fixes_applied:
                path.write_text(content, encoding="utf-8")

        report = audit_text(content, check_density=not args.no_density)
        report["fixes_applied"] = fixes_applied
        results[str(path)] = report
        if not report["passed"]:
            overall_passed = False

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for fpath, rep in results.items():
            status = "APROVADO (0 violações)" if rep["passed"] else f"REPROVADO ({rep['violation_count']} violações)"
            print(f"\n=== Auditoria Anti-Chatbotese (WP:AISIGNS) & SGSD: {fpath} ===")
            if rep.get("fixes_applied"):
                print(f"Auto-correções aplicadas (--fix): {len(rep['fixes_applied'])} ajuste(s)")
            print(f"Status: {status}")
            m = rep["metrics"]
            print(
                f"Densidade: {m['word_count']} palavras ({m['char_count']} chars) | "
                f"{m['citations_count']} citações ({m['unique_cited_sources']} fontes únicas / {m['bibliography_entries']} na bibliografia) | "
                f"{m['quantitative_metrics_count']} métricas | {m['table_count']} tabelas | {m['callout_count']} callouts | "
                f"{m['bullet_count']} bullets | {m['em_dash_count']} travessões (—)"
            )
            if rep["violations"]:
                print("\nViolações encontradas:")
                for v in rep["violations"]:
                    print(f"  - Linha {v['line']} [{v['category'].upper()}] {v['rule']}: \"{v['match']}\"")
                    print(f"    Contexto: {v['context']}")
                    print(f"    Correção: {v['suggestion']}")

    return 0 if overall_passed else 1


if __name__ == "__main__":
    sys.exit(main())
