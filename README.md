
# Contexto de Código na Detecção de Code Smells por LLMs

Repositório da implementação experimental da pesquisa intitulada
**A Influência do Contexto de Código na Ocorrência de Falsos Positivos na Detecção de Code Smells por LLMs**.

Pesquisa desenvolvida na disciplina de Qualidade de Software da Universidade Federal do Ceará (UFC) — Campus Quixadá.

## Objetivo

Investigar a influência da disponibilização de código relacionado na ocorrência de falsos positivos durante a detecção de Feature Envy e Long Method por modelos de linguagem de grande escala (LLMs).

## Metodologia

A pesquisa consiste em um estudo empírico, exploratório e comparativo, utilizando métodos Java provenientes de projetos de código aberto presentes no dataset MLCQ.

O experimento compara duas condições de análise:

- **Condição A — Método isolado:** apenas o método Java avaliado.
- **Condição B — Método contextualizado:** o método avaliado acompanhado do código da classe proprietária e, quando recuperáveis, das declarações externas diretamente referenciadas.

As classificações produzidas pelas LLMs são comparadas com os rótulos de referência consolidados a partir das avaliações humanas do dataset MLCQ.

A coleta das respostas é realizada manualmente nas interfaces das LLMs, com auxílio de uma interface gráfica desenvolvida em Python.

A preparação dos dados, a geração dos prompts, a consolidação das coletas, o processamento das respostas e o cálculo das métricas são realizados por scripts Python.

## Delineamento experimental

| Característica | Definição |
|---|---|
| Linguagem analisada | Java |
| Dataset | MLCQ 1.1 |
| Code smells | Feature Envy e Long Method |
| Condições experimentais | Método isolado e contextualizado |
| Plataformas avaliadas | ChatGPT, Gemini e Claude |
| Amostragem | Aleatória estratificada |
| Semente da amostragem | 42 |
| Casos do piloto | 4 |
| Casos principais | 20 |
| Repetições | 1 por combinação experimental |
| Consultas principais previstas | 120 |

A amostra principal é composta por cinco casos de cada um dos seguintes estratos:

- Feature Envy negativo;
- Feature Envy positivo;
- Long Method negativo;
- Long Method positivo.

Os casos do piloto não integram os resultados do experimento principal.

## Tecnologias

- Python
- pandas
- Tree-sitter
- Tree-sitter Java
- Tkinter
- Pyperclip
- Git e GitHub
- CSV e JSON

## Estrutura do projeto

| Diretório | Finalidade |
|---|---|
| `dados/brutos/` | Dataset original |
| `dados/processados/` | Dados filtrados e consolidados |
| `dados/amostras/` | Amostras, planos de consultas e registros experimentais |
| `dados/codigo/` | Métodos Java e contextos recuperados |
| `scripts/` | Scripts de processamento experimental |
| `prompts/` | Templates e prompts utilizados nas consultas |
| `respostas/` | Respostas originais coletadas das LLMs |
| `resultados/` | Respostas processadas e métricas experimentais |
| `coletas_recebidas/` | Dados recebidos de outras instâncias de coleta |
| `coleta_consolidada/` | Registros, respostas e resultados consolidados |
| `testes/` | Testes automatizados |
| `docs/` | Documentação complementar |

Os diretórios de dados recebidos e de coleta consolidada são utilizados localmente e não são versionados.

## Configuração do ambiente

### Pré-requisitos

- Python 3.12 ou 3.13 (recomendado)
- Git

### Criar o ambiente virtual

```bash
python -m venv .venv
```

### Ativar o ambiente virtual

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux ou macOS:

```bash
source .venv/bin/activate
```

### Instalar as dependências

```bash
python -m pip install -r requirements.txt
```

## Dataset

O experimento utiliza o MLCQ (Industry-Relevant Code Smell Data Set), versão 1.1.

Disponível em: https://zenodo.org/records/3666840

O arquivo `MLCQCodeSmellSamples.csv` deverá ser armazenado em `dados/brutos/`, preservando seu conteúdo original.

As avaliações são filtradas para os code smells investigados e consolidadas por par método–smell.

Os níveis de severidade são convertidos em classificações binárias:

| Severidade | Rótulo de referência |
|---|---|
| none | 0 — Ausência |
| minor | 1 — Presença |
| major | 1 — Presença |
| critical | 1 — Presença |

Quando existem múltiplas avaliações para o mesmo par método–smell, utiliza-se a maioria das classificações binárias, respeitando os critérios de exclusão estabelecidos no protocolo da pesquisa.

## Scripts

| Script | Responsabilidade |
|---|---|
| `preparar_dataset.py` | Inspecionar, filtrar, binarizar e consolidar as avaliações do MLCQ |
| `selecionar_amostra.py` | Realizar a ordenação aleatória estratificada dos candidatos |
| `recuperar_codigo.py` | Recuperar o código Java original |
| `extrair_contexto.py` | Identificar a classe proprietária e as referências do método |
| `localizar_referencias_principal.py` | Auxiliar na localização das declarações externas da amostra principal |
| `recuperar_referencias.py` | Recuperar declarações externas específicas |
| `recuperar_referencias_lote.py` | Recuperar declarações externas em lote |
| `montar_contexto.py` | Construir as condições experimentais do piloto |
| `montar_contexto_principal.py` | Construir as condições experimentais da amostra principal |
| `gerar_prompts.py` | Gerar os prompts e o planejamento do piloto |
| `gerar_prompts_principal.py` | Gerar os prompts e o planejamento principal |
| `preparar_pacote_coleta.py` | Preparar o pacote independente de coleta |
| `interface_coleta.py` | Auxiliar na realização e no registro das consultas |
| `consolidar_coletas.py` | Consolidar registros e respostas de diferentes instâncias de coleta |
| `processar_respostas.py` | Validar e normalizar as respostas coletadas |
| `calcular_metricas.py` | Calcular as métricas descritivas e comparações pareadas |

## Execução experimental

Todos os comandos devem ser executados a partir da raiz do repositório.

### Interface de coleta

A coleta é realizada manualmente nas plataformas das LLMs, utilizando a interface gráfica para organizar as consultas e armazenar as respostas.

```powershell
python scripts/interface_coleta.py
```

Cada consulta deve ser realizada em uma conversa independente, mantendo as configurações experimentais estabelecidas.

Os rótulos de referência do dataset não devem ser disponibilizados aos modelos.

### Experimento piloto

O piloto foi utilizado para verificar o funcionamento operacional dos prompts, da interface de coleta, do armazenamento e do processamento das respostas.

Foram realizadas 18 consultas:

| Plataforma | Consultas realizadas |
|---|---:|
| ChatGPT | 8 |
| Gemini | 8 |
| Claude | 2 |
| Total | 18 |

A quantidade de consultas do Claude foi limitada pela disponibilidade da plataforma durante o piloto.

Os registros e resultados do piloto são mantidos separadamente dos dados do experimento principal.

### Recebimento das coletas

Os registros e as respostas provenientes de outras instâncias de coleta devem ser armazenados no diretório `coletas_recebidas/`, preservando a estrutura original:

```text
coletas_recebidas/
├── dados/
│   └── amostras/
│       └── registro_coleta_principal.csv
└── respostas/
    └── principal/
```

Os arquivos recebidos não devem sobrescrever os registros e as respostas da coleta original.

### Consolidação das coletas

Após o recebimento dos dados, execute:

```powershell
python scripts/consolidar_coletas.py --fontes "." "coletas_recebidas" --destino "coleta_consolidada"
```

O script consolida os registros por identificador de consulta, preserva as respostas originais, verifica a integridade dos arquivos e identifica conflitos.

Os dados consolidados são armazenados em um diretório independente, sem modificar as fontes originais.

O diretório de destino não deve existir antes da execução.

### Processamento das respostas

O processamento valida a estrutura das respostas JSON e extrai a classificação binária e a justificativa fornecida por cada modelo.

As respostas originais são preservadas.

#### Experimento piloto

```powershell
python scripts/processar_respostas.py --etapa piloto
```

Arquivo gerado:

```text
resultados/piloto/respostas_processadas.csv
```

#### Experimento principal consolidado

```powershell
python scripts/processar_respostas.py --etapa principal --raiz coleta_consolidada
```

Arquivo gerado:

```text
coleta_consolidada/resultados/principal/respostas_processadas.csv
```

As respostas são classificadas operacionalmente como:

- `original`: resposta válida no formato original;
- `normalizado`: resposta válida após normalização de formatação;
- `invalida`: resposta que não atende aos critérios de validação;
- `nao_processada`: consulta não concluída.

### Cálculo das métricas

O cálculo utiliza as classificações processadas e os rótulos de referência consolidados do MLCQ.

A análise considera os mesmos pares método–smell nas duas condições experimentais, separadamente por modelo e tipo de code smell.

Somente casos com respostas válidas em ambas as condições integram a comparação pareada.

#### Experimento piloto

```powershell
python scripts/calcular_metricas.py --etapa piloto --respostas resultados/piloto/respostas_processadas.csv --destino resultados/piloto/metricas
```

#### Experimento principal

```powershell
python scripts/calcular_metricas.py --etapa principal --respostas coleta_consolidada/resultados/principal/respostas_processadas.csv --destino coleta_consolidada/resultados/principal/metricas
```

Os diretórios de destino das métricas não devem existir antes da execução, evitando sobrescritas acidentais.

## Métricas experimentais

São utilizadas as métricas estabelecidas no protocolo da pesquisa.

| Métrica | Fórmula ou procedimento |
|---|---|
| Verdadeiros positivos (VP) | Contagem de casos positivos corretamente classificados |
| Verdadeiros negativos (VN) | Contagem de casos negativos corretamente classificados |
| Falsos positivos (FP) | Contagem de casos negativos classificados como positivos |
| Falsos negativos (FN) | Contagem de casos positivos classificados como negativos |
| Taxa de falsos positivos (FPR) | FP / (FP + VN) |
| Precisão | VP / (VP + FP) |
| Recall | VP / (VP + FN) |
| F1-score | 2 × Precisão × Recall / (Precisão + Recall) |
| Variação da FPR | (FPR da condição B − FPR da condição A) × 100 |

A variação da FPR é expressa em pontos percentuais.

Também são contabilizadas as transições pareadas dos casos negativos:

| Transição | Descrição |
|---|---|
| FP → VN | Falso positivo desapareceu |
| VN → FP | Falso positivo surgiu |
| FP → FP | Falso positivo persistiu |
| VN → VN | Classificação negativa correta foi mantida |

As métricas com denominadores iguais a zero são registradas como indefinidas.

As respostas inválidas, as consultas ausentes e as perdas de pareamento são registradas separadamente.

## Arquivos de resultados

O script de métricas gera quatro arquivos:

| Arquivo | Finalidade |
|---|---|
| `metricas_por_condicao.csv` | Matriz de confusão e métricas por condição, modelo e smell |
| `comparacao_condicoes.csv` | Comparação das métricas entre as condições A e B |
| `transicoes_pareadas.csv` | Transições das classificações dos casos negativos |
| `perdas_pareamento.csv` | Registro das perdas e dos casos não incluídos na comparação pareada |

Os resultados do piloto permanecem separados dos resultados do experimento principal.

## Testes automatizados

Os testes utilizam dados sintéticos e diretórios temporários, sem modificar os dados experimentais originais.

Para executá-los:

```powershell
python -m unittest discover -s testes -v
```

Os testes integrados verificam:

- Consolidação de duas instâncias de coleta;
- Processamento das respostas consolidadas;
- Cálculo das métricas experimentais;
- Comparações e transições pareadas;
- Detecção de divergências nos hashes das respostas;
- Proteção contra sobrescrita dos dados.

## Documentação complementar

- [Critérios de construção do contexto](docs/criterios_contexto.md)
- [Procedimento de coleta](docs/procedimento_coleta.md)
- [Validação do piloto](docs/validacao_piloto.md)

## Reprodutibilidade

Os scripts, critérios de seleção, prompts, configurações experimentais e procedimentos de cálculo das métricas são documentados para permitir a reprodução do estudo.

A recuperação do código utiliza as revisões dos repositórios registradas no dataset MLCQ.

Os registros experimentais preservam informações sobre os casos selecionados, modelos utilizados, condições experimentais, respostas coletadas e verificações de integridade.

O processamento e o cálculo das métricas são realizados deterministicamente por scripts Python.

A interpretação científica dos resultados, a análise qualitativa das justificativas e a elaboração das conclusões são de responsabilidade exclusiva dos pesquisadores.

A disponibilização dos artefatos deve respeitar as licenças dos dados e dos códigos de terceiros.

## Pesquisadores

- Carlos Eduardo Teixeira Alves
- Carlos Eduardo Alves de Almeida

## Orientação

Profa. Carla Ilane Moreira Bezerra.

## Situação do projeto

- [x] Preparação e consolidação do dataset
- [x] Amostragem estratificada
- [x] Recuperação dos métodos e contextos
- [x] Geração dos prompts
- [x] Desenvolvimento da interface de coleta
- [x] Execução do experimento piloto
- [x] Processamento das respostas do piloto
- [x] Implementação da consolidação das coletas
- [x] Implementação do cálculo das métricas
- [x] Execução das métricas do piloto
- [x] Testes integrados iniciais com dados sintéticos
- [ ] Conclusão da coleta experimental principal
- [ ] Consolidação das respostas principais
- [ ] Processamento das respostas principais
- [ ] Cálculo das métricas principais
- [ ] Análise científica dos resultados
- [ ] Finalização do artigo científico
