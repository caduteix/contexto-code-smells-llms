
# Procedimento de Coleta Experimental

## 1. Objetivo da pesquisa

A pesquisa investiga a influência da disponibilização de contexto adicional de código na ocorrência de falsos positivos na detecção de code smells por modelos de linguagem de grande escala (LLMs).

São investigados dois tipos de code smells:

- **Feature Envy:** ocorre quando um método apresenta interesse excessivo em dados ou funcionalidades de outra classe.
- **Long Method:** ocorre quando um método apresenta tamanho excessivo em relação à sua responsabilidade, dificultando sua compreensão e manutenção.

## 2. Condições experimentais

Cada caso é analisado em duas condições distintas.

### Condição A — Método isolado

A LLM recebe exclusivamente o código-fonte do método investigado, sem informações adicionais sobre a classe à qual ele pertence.

### Condição B — Método contextualizado

A LLM recebe:

- Código completo da classe proprietária, contendo o método investigado;
- Declarações de membros externos diretamente referenciados pelo método, quando recuperáveis no repositório e na revisão original.

O método investigado não deve ser apresentado de forma duplicada.

Dependências externas ao repositório e dependências transitivas não são incluídas, conforme a delimitação experimental.

As instruções fornecidas à LLM são equivalentes nas duas condições. A diferença experimental consiste no contexto de código disponibilizado.

O objetivo é verificar se o contexto adicional influencia a classificação produzida pelo modelo.

## 3. Modelos avaliados

As plataformas selecionadas para o experimento são:

- ChatGPT;
- Gemini;
- Claude.

Os nomes exatos dos modelos, suas versões e seus modos de execução devem ser registrados conforme apresentados nas respectivas interfaces.

A configuração utilizada deve permanecer constante durante a coleta principal, especialmente entre as condições A e B.

Não alterar o modelo ou o modo de execução durante a coleta sem registrar e justificar a ocorrência.

## 4. Organização do experimento

### 4.1. Amostra piloto

O piloto foi realizado para verificar:

- A adequação operacional dos prompts;
- O formato das respostas;
- A viabilidade de envio das entradas;
- A viabilidade operacional da coleta;
- O procedimento de armazenamento e processamento das respostas.

Foram utilizados quatro casos:

- P01: Feature Envy;
- P02: Feature Envy;
- P03: Long Method;
- P04: Long Method.

Distribuição das consultas:

| Plataforma | Casos | Consultas |
|---|---:|---:|
| ChatGPT | 4 | 8 |
| Gemini | 4 | 8 |
| Claude | 1 | 2 |
| Total | - | 18 |

O Claude foi avaliado no piloto apenas no caso P01, devido às limitações de utilização da plataforma gratuita e à escolha desse caso para verificar a viabilidade de envio do contexto.

As 18 respostas foram armazenadas e processadas.

Os resultados do piloto são mantidos separadamente e não integram as métricas do experimento principal.

### 4.2. Experimento principal

O experimento principal é composto por 20 pares método-smell, selecionados por amostragem aleatória estratificada com semente 42.

A distribuição dos casos é apresentada a seguir:

| Estrato | Quantidade |
|---|---:|
| Feature Envy negativo | 5 |
| Feature Envy positivo | 5 |
| Long Method negativo | 5 |
| Long Method positivo | 5 |
| Total | 20 |

Cada caso deve ser avaliado nas duas condições experimentais pelos três modelos.

É utilizada uma execução por combinação de caso, condição e modelo.

Total planejado:

20 casos × 2 condições × 3 modelos = 120 consultas.

Os casos do piloto não fazem parte da amostra principal.

### 4.3. Distribuição das consultas

As consultas podem ser distribuídas entre os pesquisadores para reduzir o esforço operacional da coleta.

Sempre que possível, as condições A e B de uma mesma combinação de caso e modelo devem ser realizadas pelo mesmo pesquisador.

A distribuição das consultas não altera os prompts, os casos selecionados ou as condições experimentais.

A identificação do pesquisador responsável é registrada nos metadados de cada consulta.

## 5. Organização dos arquivos

Os prompts são gerados automaticamente por scripts Python, não sendo necessário elaborá-los manualmente.

### 5.1. Prompts

Os prompts são organizados separadamente por etapa experimental:

- `prompts/piloto/`
- `prompts/principal/`

Cada arquivo contém o prompt completo que deverá ser enviado à LLM.

### 5.2. Planos de consultas

Os planos experimentais estão localizados em:

- `dados/amostras/plano_consultas_piloto.csv`
- `dados/amostras/plano_consultas_principal.csv`

Esses arquivos identificam as consultas previstas, as plataformas, os casos, as condições experimentais e a ordem planejada.

### 5.3. Registros de coleta

Os registros de execução são armazenados em:

- `dados/amostras/registro_coleta_piloto.csv`
- `dados/amostras/registro_coleta_principal.csv`

Os registros preservam as informações necessárias para identificar e rastrear cada consulta.

### 5.4. Respostas

As respostas são armazenadas individualmente, separadas por etapa e plataforma:

```text
respostas/
├── piloto/
│   ├── chatgpt/
│   ├── gemini/
│   └── claude/
└── principal/
    ├── chatgpt/
    ├── gemini/
    └── claude/
```

Os nomes dos arquivos seguem os identificadores das consultas.

## 6. Configuração das plataformas

Antes de iniciar as consultas:

- Selecionar o modelo definido para a pesquisa;
- Manter o mesmo modo de execução;
- Desativar memória e personalização, quando possível;
- Desativar pesquisa na internet, quando possível;
- Não utilizar ferramentas adicionais;
- Iniciar uma nova conversa para cada consulta;
- Não utilizar projetos com instruções personalizadas.

Caso alguma configuração não possa ser controlada, registrar essa limitação.

## 7. Procedimento de execução

A coleta é realizada manualmente nas interfaces das LLMs, com auxílio de uma interface gráfica desenvolvida em Python.

Para iniciar a interface, executar na raiz do repositório:

```powershell
python scripts/interface_coleta.py
```

Na interface:

1. Selecionar a etapa experimental.
2. Selecionar a plataforma.
3. Informar o nome exato do modelo.
4. Informar o modo de execução.
5. Informar o pesquisador responsável.
6. Iniciar ou retomar a coleta.
7. Identificar a consulta apresentada pela interface.
8. Copiar integralmente o prompt.
9. Abrir uma nova conversa na plataforma selecionada.
10. Conferir o modelo e o modo de execução.
11. Colar e enviar o prompt sem modificações.
12. Aguardar a resposta completa.
13. Copiar integralmente a resposta recebida.
14. Colar a resposta na interface de coleta.
15. Salvar a resposta e avançar para a próxima consulta.

A interface é responsável por auxiliar no armazenamento das respostas e no preenchimento dos registros de execução.

As respostas não devem ser modificadas antes do armazenamento.

## 8. Exemplo de execução

Considere a consulta:

`chatgpt_P01_A_R01`

Significado:

- `chatgpt`: plataforma utilizada;
- `P01`: identificador do caso piloto;
- `A`: condição de método isolado;
- `R01`: primeira execução.

O prompt correspondente está localizado em:

`prompts/piloto/P01/condicao_a.txt`

A resposta é armazenada em:

`respostas/piloto/chatgpt/chatgpt_P01_A_R01.txt`

Para executar a condição B, deverá ser aberta outra conversa, independente da anterior.

## 9. Formato esperado das respostas

As LLMs são instruídas a retornar um objeto JSON contendo exclusivamente dois campos:

```json
{
    "present": true,
    "justification": "Justificativa da classificação."
}
```

O campo `present` representa a classificação:

- `true`: a LLM identificou a presença do code smell;
- `false`: a LLM identificou a ausência do code smell.

O campo `justification` contém a justificativa apresentada pelo modelo.

Esse JSON é apenas um exemplo de formato e não representa a resposta esperada de nenhum caso.

A resposta original deverá ser preservada mesmo quando não estiver no formato solicitado.

Não corrigir, resumir ou reescrever a resposta.

## 10. Registro de coleta

| Campo | Descrição |
|---|---|
| consulta_id | Identificador único da consulta |
| plataforma | Plataforma utilizada |
| identificador | Identificador experimental do caso |
| condicao | Condição A ou B |
| repeticao | Número da execução |
| ordem | Ordem planejada de execução |
| arquivo_prompt | Caminho do prompt |
| modelo | Nome exato do modelo utilizado |
| modo | Modo de execução selecionado |
| pesquisador | Responsável pela consulta |
| data_hora | Data e horário da execução |
| arquivo_resposta | Caminho da resposta |
| status | Situação da consulta |
| observacoes | Falhas e ocorrências relevantes |
| url_conversa | Endereço da conversa, quando registrado |
| sha256_prompt | Hash de integridade do prompt |
| sha256_resposta | Hash de integridade da resposta |

Exemplo de data e horário:

`2026-12-04T15:30:00-03:00`

Status de coleta:

- `pendente_validacao`: consulta ainda não liberada;
- `pendente`: consulta liberada, mas não executada;
- `concluida`: resposta recebida e armazenada;
- `falha_execucao`: erro que impediu a consulta;
- `limite_utilizacao`: limite da plataforma atingido.

O status `concluida` não significa que a classificação está correta, apenas que uma resposta foi recebida e armazenada.

## 11. Tratamento de falhas

Caso ocorra algum problema:

- Registrar a ocorrência no campo `observacoes`;
- Preservar qualquer resposta recebida;
- Não trocar de modelo;
- Não alterar ou reduzir o prompt;
- Não substituir o caso por iniciativa própria;
- Comunicar a ocorrência aos pesquisadores.

Caso o limite gratuito seja atingido, interromper a coleta naquela plataforma até que seja possível continuar utilizando o mesmo modelo.

Eventuais novas tentativas devem ser documentadas, preservando as tentativas anteriores e respeitando o delineamento experimental.

Não selecionar respostas com base na qualidade percebida das classificações.

## 12. Restrições metodológicas

Durante a coleta, o pesquisador não deverá:

- Modificar as instruções dos prompts;
- Informar os rótulos de referência do MLCQ;
- Enviar informações adicionais às LLMs;
- Reutilizar conversas anteriores;
- Solicitar correções das classificações;
- Escolher respostas com base em sua qualidade;
- Descartar respostas consideradas incorretas;
- Alterar a ordem planejada das consultas sem justificativa;
- Utilizar IA para interpretar os resultados experimentais.

## 13. Recebimento das coletas

Os pesquisadores que realizarem consultas em instâncias independentes devem disponibilizar os registros de coleta e as respostas originais, preservando a estrutura de arquivos.

O conteúdo recebido deve ser armazenado no diretório:

`coletas_recebidas/`

Estrutura esperada:

```text
coletas_recebidas/
├── dados/
│   └── amostras/
│       └── registro_coleta_principal.csv
└── respostas/
    └── principal/
```

Os arquivos recebidos não devem sobrescrever os registros e respostas existentes na instância original do projeto.

Não é necessário processar as respostas antes do envio.

## 14. Consolidação das coletas

A consolidação é realizada pelo script:

`scripts/consolidar_coletas.py`

Executar:

```powershell
python scripts/consolidar_coletas.py --fontes "." "coletas_recebidas" --destino "coleta_consolidada"
```

O procedimento considera o identificador único de cada consulta para unificar os registros.

A consolidação deve:

- Preservar os registros originais;
- Preservar as respostas brutas;
- Identificar registros duplicados;
- Detectar conflitos entre respostas;
- Verificar a integridade dos arquivos;
- Evitar sobrescritas indevidas;
- Preservar as informações de rastreabilidade.

O resultado é armazenado em um diretório independente:

```text
coleta_consolidada/
├── dados/
│   └── amostras/
│       └── registro_coleta_principal.csv
└── respostas/
    └── principal/
```

O diretório de destino não deve existir antes da execução.

Eventuais conflitos devem ser revisados pelos pesquisadores antes do processamento das respostas.

## 15. Processamento das respostas

O processamento é realizado pelo script:

`scripts/processar_respostas.py`

O script valida a estrutura das respostas e extrai as classificações binárias e as justificativas.

São reconhecidas quatro situações:

| Formato | Descrição |
|---|---|
| original | Resposta válida sem necessidade de normalização |
| normalizado | Resposta válida após normalização de formatação |
| invalida | Resposta que não atende aos critérios de validação |
| nao_processada | Consulta não concluída |

As normalizações são restritas a problemas de representação e formatação, sem modificar semanticamente a classificação ou a justificativa.

As respostas originais são preservadas.

### 15.1. Processamento do piloto

```powershell
python scripts/processar_respostas.py --etapa piloto
```

Arquivo gerado:

`resultados/piloto/respostas_processadas.csv`

### 15.2. Processamento principal

Após a consolidação:

```powershell
python scripts/processar_respostas.py --etapa principal --raiz coleta_consolidada
```

Arquivo gerado:

`coleta_consolidada/resultados/principal/respostas_processadas.csv`

## 16. Cálculo das métricas

O cálculo das métricas é realizado deterministicamente pelo script:

`scripts/calcular_metricas.py`

As classificações processadas são comparadas com os rótulos de referência consolidados a partir das avaliações humanas do MLCQ.

### 16.1. Matriz de confusão

| Classificação | Referência MLCQ | Predição da LLM |
|---|---|---|
| Verdadeiro positivo (VP) | Presença | Presença |
| Verdadeiro negativo (VN) | Ausência | Ausência |
| Falso positivo (FP) | Ausência | Presença |
| Falso negativo (FN) | Presença | Ausência |

### 16.2. Métricas quantitativas

As métricas seguem o protocolo da pesquisa.

| Métrica | Fórmula |
|---|---|
| Taxa de falsos positivos (FPR) | FP / (FP + VN) |
| Precisão | VP / (VP + FP) |
| Recall | VP / (VP + FN) |
| F1-score | 2 × Precisão × Recall / (Precisão + Recall) |
| Variação da FPR | (FPR_B - FPR_A) × 100 |

A variação da FPR é expressa em pontos percentuais.

As métricas com denominador igual a zero são registradas como indefinidas.

### 16.3. Comparação pareada

A unidade de análise é o par método-smell.

As condições A e B são comparadas considerando os mesmos casos, dentro de cada combinação de modelo e tipo de code smell.

Somente casos com respostas válidas nas duas condições integram a comparação pareada.

Consultas ausentes, respostas inválidas e casos não previstos no plano são registrados separadamente.

### 16.4. Transições dos casos negativos

Para os casos cujo rótulo de referência indica ausência do smell, são contabilizadas as seguintes transições:

| Condição A | Condição B | Interpretação |
|---|---|---|
| FP | VN | Falso positivo desapareceu |
| VN | FP | Falso positivo surgiu |
| FP | FP | Falso positivo persistiu |
| VN | VN | Classificação negativa correta foi mantida |

### 16.5. Cálculo das métricas do piloto

```powershell
python scripts/calcular_metricas.py --etapa piloto --respostas resultados/piloto/respostas_processadas.csv --destino resultados/piloto/metricas
```

Os resultados do piloto possuem finalidade exploratória e operacional e não integram os resultados principais.

### 16.6. Cálculo das métricas principais

```powershell
python scripts/calcular_metricas.py --etapa principal --respostas coleta_consolidada/resultados/principal/respostas_processadas.csv --destino coleta_consolidada/resultados/principal/metricas
```

Os diretórios de destino não devem existir antes da execução, evitando sobrescritas acidentais.

## 17. Organização dos resultados

O cálculo das métricas gera quatro arquivos:

| Arquivo | Finalidade |
|---|---|
| metricas_por_condicao.csv | Matriz de confusão e métricas por modelo, smell e condição |
| comparacao_condicoes.csv | Comparação entre as condições A e B |
| transicoes_pareadas.csv | Transições das classificações dos casos negativos |
| perdas_pareamento.csv | Registro dos casos não incluídos na comparação pareada |

Os resultados do piloto são armazenados em:

`resultados/piloto/metricas/`

Os resultados principais consolidados são armazenados em:

`coleta_consolidada/resultados/principal/metricas/`

## 18. Relação com as questões de pesquisa

| Questão | Evidências e métricas |
|---|---|
| RQ1 | Falsos positivos, FPR, variação da FPR e transições pareadas |
| RQ2 | Matrizes de confusão, precisão, recall e F1-score |
| RQ3 | Comparação da influência do contexto entre Feature Envy e Long Method |
| RQ4 | Comparação da influência do contexto entre os modelos avaliados |

A análise deve considerar os denominadores, as perdas de pareamento e as limitações da amostra.

Uma redução de falsos positivos deve ser examinada em conjunto com as demais métricas de desempenho, evitando interpretar isoladamente a FPR.

## 19. Validação dos scripts

Os testes automatizados utilizam dados sintéticos e diretórios temporários, sem modificar os dados experimentais reais.

Para executar os testes:

```powershell
python -m unittest discover -s testes -v
```

Os testes integrados iniciais verificam:

- Consolidação de duas instâncias de coleta;
- Processamento das respostas consolidadas;
- Cálculo das métricas com valores esperados conhecidos;
- Comparações e transições pareadas;
- Detecção de divergências nos hashes das respostas;
- Proteção contra sobrescrita dos dados.

A aprovação dos testes não elimina a necessidade de conferência dos dados experimentais pelos pesquisadores.

## 20. Interpretação científica

A interpretação científica dos resultados será realizada exclusivamente pelos pesquisadores.

Os scripts Python são responsáveis apenas pela organização, validação, processamento e cálculo determinístico das métricas.

As justificativas fornecidas pelas LLMs nos casos em que a classificação mudou deverão ser examinadas manualmente, conforme estabelecido no protocolo.

As LLMs constituem objetos de avaliação da pesquisa e não devem ser utilizadas para interpretar os resultados, responder às questões de pesquisa ou elaborar conclusões baseadas nos dados experimentais.

Os resultados do piloto e do experimento principal devem permanecer separados.

As conclusões devem respeitar o caráter exploratório do estudo, as limitações da amostra e as condições experimentais efetivamente executadas.
