---
name: anti-chatbotese
description: >-
  Enforces strict Anti-Chatbotese writing standards and the PESQUISA SGSD dialectical synthesis
  protocol, backed by the live Wikipedia community field guide (Wikipedia:Signs of AI writing /
  WP:AISIGNS). Use whenever writing, reviewing, editing, or auditing articles, documentation,
  reports, or prose to eliminate LLM clichés, negative parallelisms, trailing participle clauses,
  puffery, copula avoidance, em-dash abuse, and telegraphic bullet points.
---

# Anti-Chatbotese (`WP:AISIGNS`) & Síntese Dialética PESQUISA SGSD

Esta skill elimina vícios linguísticos, sintáticos e estruturais típicos de grandes modelos de linguagem (LLMs), utilizando como base viva o guia comunitário da Wikipédia (**[Wikipedia:Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)** — `WP:AISIGNS` / `WikiProject AI Cleanup`) combinado ao protocolo editorial **PESQUISA SGSD**.

---

## 1. Sincronização Viva com a Wikipédia (`WP:AISIGNS`)

Como a página `Wikipedia:Signs of AI writing` é continuamente atualizada pela comunidade de editores da Wikipédia à medida que novos modelos (GPT, Claude, Gemini, DeepSeek) desenvolvem novos cacoetes, você pode sincronizar a base local a qualquer momento executando:

```bash
python3 ~/.agents/skills/anti-chatbotese/scripts/audit_anti_chatbotese.py --sync-wikipedia
```

- **Endpoint consultado:** `https://en.wikipedia.org/w/api.php?action=parse&page=Wikipedia:Signs_of_AI_writing&prop=wikitext&format=json`
- **Cache atualizado automaticamente:** `~/.agents/skills/anti-chatbotese/references/wp_aisigns_live.json` (contendo todos os atalhos `WP:*`, seções ativas e mais de 100 expressões *"Words to watch"* extraídas em tempo real).

---

## 2. Taxonomia Completa de Bloqueio (`WP:AISIGNS` + SGSD)

### 2.1 Vocabulário Banido (`WP:AIVOCAB` / `WP:AIPUFFERY` / `WP:AILEGACY`)
Proibido utilizar, em português ou inglês:
- **Verbos inflados:** *mergulhar / mergulho profundo* (*delve / deep dive*), *sublinhar* (*underscore*), *fomentar* (*foster*), *ostentar* (*boast*), *desbloquear potencial* (*unlock potential*).
- **Metáforas gastas:** *tapeçaria* (*rich tapestry*), *farol de inovação/esperança* (*beacon of...*), *divisor de águas* (*watershed moment / key turning point*), *marca indelével* (*indelible mark*), *profundamente enraizado* (*deeply rooted*), *no coração de* (*in the heart of*).
- **Adjetivos de relevância artificial:** *crucial*, *pivotal*, *primordial*, *paramount*, *vibrante* (*vibrant*), *meticuloso / meticulosamente* (*meticulous / meticulously*), *intrincado* (*intricate / intricacies*).
- **Aberturas e fechos vazios:** *"Cenário/paisagem em constante transformação/evolução"* (*"evolving landscape"*), *"No mundo dinâmico de hoje"*, *"No/ao final do dia"* (*"at the end of the day"*), *"É/serve como um testamento de"* (*"stands/serves as a testament to"*), *"Desempenha um papel fundamental/crucial/chave"* (*"plays a pivotal/crucial/vital role"*).

### 2.2 Estruturas Sintáticas Banidas
- **Paralelismo Negativo / Falsa Antítese (`WP:AIPARALLEL`):**
  - Banido: *"Não se trata apenas de A, trata-se de B"*, *"Não é X, é Y"*, *"Mais do que A, é B"*, *"Longe de ser apenas X, representa Y"*, *"It's not just X, it's Y"*, *"Not only X, but also Y"*.
  - Substituição: Afirme diretamente o que o sistema ou conceito faz e qual o seu mecanismo.
- **Orações Subordinadas Gerundistas de Cauda (`WP:SUPERFICIAL` — Trailing Participle Clauses):**
  - Banido: Encerrar frases com gerúndio opinativo para inflar importância (*"...destacando/sublinhando/evidenciando sua importância..."*, *"...garantindo assim..."*, *"...refletindo seu legado duradouro..."*, *"...highlighting/underscoring its significance..."*).
  - Substituição: Feche a oração no dado factual ou apresente uma consequência quantificável.
- **Fuga de Cópula Simples (`WP:AINOCOPULA`):**
  - Banido: Trocar *"é/são"* ou *"tem/possui"* por circunlóquios promocionais como *"serve como"*, *"posiciona-se como"*, *"detém a distinção de ser"* (*"holds the distinction of being"*), *"apresenta uma ampla gama de"* (*"features a diverse array of"*), ou iniciar definições com *"refere-se a"* (*"refers to"*).
- **Freios Preventivos e Atribuições Vagas (`WP:AIDISCLAIMER` / `WP:AIWEASEL`):**
  - Banido: *"Mas lembre-se"*, *"No entanto, é importante notar/ressaltar que"*, *"Vale ressaltar que"*, *"Especialistas apontam"* / *"Observadores citam"* (sem citar a fonte real).
- **Conclusões Enlatadas e Epifanias (`WP:INCONCLUSION` / `WP:FACESCHALLENGES`):**
  - Banido: *"Em suma"*, *"Em resumo"*, *"In conclusion"*, *"Apesar desses desafios, X continua a prosperar"*, ou reflexões morais sobre *"o futuro da humanidade"* e *"a verdadeira essência de X"*.
- **Tricolon Compulsivo (`WP:RO3` — Rule of Three):**
  - Banido: Trios simétricos de adjetivos ou verbos usados apenas por efeito rítmico (*"ágil, robusto e escalável"*).

### 2.3 Formatação, Densidade e Estilo (`WP:AILIST` / `WP:AIDASH` / `WP:AIEMOJI`)
- **Prosa densa acima de listas fragmentadas (`WP:AILIST`):** Proibido quebrar parágrafos explicativos em bullets telegráficos (< 6 palavras). Quando usar listas, cada item deve conter prefixo analítico em negrito seguido de uma oração completa e fundamentada.
- **Controle de travessões (`WP:AIDASH`):** Não use travessões (`—`) como pontuação padrão em todas as frases.
- **Zero emojis decorativos (`WP:AIEMOJI`):** Proibido usar 🚀, ✨, 🔍, 🌐, 🔒, 🎯, 🔥, 🤖. (Em relatórios técnicos SGSD, apenas `📌`, `⚠️` e `💡` são permitidos dentro de blocos de callout).
- **Títulos técnicos diretos (`WP:AITITLECASE`):** Proibido usar títulos com clichês como *"A Arte de X"*, *"Além do Básico"*, *"Desvendando o Poder de X"*, *"Desafios e Perspectivas Futuras"*.

---

## 3. Auditoria Determinística Obrigatória

Sempre que redigir ou revisar um arquivo Markdown ou texto técnico, execute o linter determinístico:

```bash
python3 ~/.agents/skills/anti-chatbotese/scripts/audit_anti_chatbotese.py caminho/do/arquivo.md
```

- Para auditar textos gerais sem exigir a regra de densidade de bullets SGSD, adicione `--no-density`.
- Se `violation_count > 0`, corrija todas as linhas apontadas pelo script e execute-o novamente até obter `APROVADO (0 violações)`.
