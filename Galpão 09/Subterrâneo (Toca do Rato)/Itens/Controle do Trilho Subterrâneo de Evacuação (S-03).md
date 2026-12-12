---
tags: [item, galpao-09, subterraneo, toca-do-rato, estacao-s03, trilho, selagem]
campanha: "[[Convergência Macabra]]"
ato_relacionado: "[[Ato 1 - Infiltração no Galpão da Roxxon]]"
atos_impactados:
  - "[[Ato 2 - O Impasse no Contêiner]]"
andar: "[[Subterrâneo (Toca do Rato) - Grande Galpão e Ala C-04]]"
estacao: "[[Estação S-03 - Engenharia de Carga, Telemetria Banda R-616 e Controle C-04]]"
---

# Controle do Trilho Subterrâneo de Evacuação (S-03)

**Navegação:** [[Ato 1 - Infiltração no Galpão da Roxxon#Roteiro Cronológico do Galpão 09 (Salas, Handouts e Recursos)|Ato 1]] → [[Subterrâneo (Toca do Rato) - Grande Galpão e Ala C-04|Subterrâneo (Toca do Rato)]] → [[Estação S-03 - Engenharia de Carga, Telemetria Banda R-616 e Controle C-04|Estação S-03]] → **Controle do Trilho de Evacuação**

## Estado na sessão
- [ ] Operador Técnico abordado de forma pacífica e mantido vivo → trilho travado sem selagem
- [ ] Protocolo de Selagem disparado *(por susto/combate ou morte do operador via pulseira de homem-morto)*
- [ ] Trilho subterrâneo cancelado via console (`Logic TN 14`) ou travas hidráulicas destruídas (`Defesa 12`, `20` de dano)

---

## Mecânica do Protocolo de Selagem e Gatilho de Homem-Morto (`d616`)
O **Protocolo de Selagem** desliza a `Câmara C-04` para fora do salão por um túnel subterrâneo blindado em **`2 rodadas`**. Ele é acionado em três casos (salvo se já foi bloqueado remotamente na [[Sala E-05 - Central de CFTV, Servidores e Controle|Sala E-05]]):
1. **Pânico ou abordagem hostil:** se o Operador Técnico se assustar, for ameaçado com armas ou ver combate irromper no salão, ele aciona a chave acrílica na console.
2. **Gatilho de Homem-Morto (morte do operador):** o operador usa uma **pulseira biométrica** conectada ao sistema. **Matar o operador dispara automaticamente a selagem da `Câmara C-04`** — eliminar o técnico não impede a evacuação.
3. **Morte de [[Cheese (Pesquisador da Roxxon)|Cheese]] na [[Estação S-02 - Prontuário Biométrico de Brie Fromage (Ativo NX-01)|Estação S-02]] antes da visita:** o operador vê o Duende Vermelho, entra em pânico e vira a chave. Não há teste para impedir.

| Parâmetro | Regra em jogo (`d616`) |
| :--- | :--- |
| **Prazo de evacuação** | **`2 rodadas`** completas após o acionamento |
| **Prevenção pacífica (ideal)** | Abordar o Operador Técnico de forma calma e não violenta (`Ego TN 12`, **Edge** com provas da `S-01`/`S-02`): ele mesmo insere a trava de manutenção sem selar a `C-04` |
| **Nocaute não letal silencioso** | Não dispara o gatilho de homem-morto (pulso permanece estável), mas exige travar o console manualmente |
| **Cancelamento por console** | **`Logic TN 14`** neste terminal da `Estação S-03` |
| **Cancelamento físico** | **`20` pontos de dano** nas travas hidráulicas do trilho (**`Defesa 12`**) |

## Handout vinculado
* [[DOC-RX-19 - Engenharia de Carga, Telemetria Banda R-616 e Controle C-04]]
