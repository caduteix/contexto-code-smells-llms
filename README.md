
# Contexto de Código na Detecção de Code Smells por LLMs

Repositório da implementação experimental da pesquisa intitulada
**A Influência do Contexto de Código na Ocorrência de Falsos Positivos na Detecção de Code Smells por LLMs**.

Pesquisa desenvolvida na disciplina de Qualidade de Software da Universidade Federal do Ceará (UFC) — Campus Quixadá.

## Objetivo

Investigar a influência da disponibilização de código relacionado na ocorrência de falsos positivos durante a detecção de Feature Envy e Long Method por modelos de linguagem de grande escala (LLMs).

## Metodologia

O experimento compara duas condições de análise:

- **Método isolado:** apenas o método Java avaliado.
- **Método contextualizado:** o mesmo método acompanhado de código relacionado.

As classificações produzidas pelas LLMs serão comparadas com os rótulos de referência obtidos a partir das avaliações humanas do dataset MLCQ.

A coleta das respostas será realizada manualmente nas interfaces das LLMs, enquanto a preparação dos dados, a geração dos prompts e o cálculo das métricas serão realizados por scripts Python.

## Tecnologias

- Python
- pandas
- Git e GitHub
- CSV e JSONL

## Estrutura do projeto

| Diretório | Finalidade |
|---|---|
| `dados/brutos/` | Dataset original |
| `dados/processados/` | Dados filtrados e consolidados |
| `dados/amostras/` | Casos selecionados para o experimento |
| `dados/codigo/` | Métodos Java e contextos recuperados |
| `scripts/` | Scripts de processamento experimental |
| `prompts/` | Prompts utilizados nas consultas |
| `respostas/` | Respostas coletadas das LLMs |
| `resultados/` | Métricas, tabelas e gráficos |
| `testes/` | Testes automatizados |
| `docs/` | Documentação complementar |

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

## Reprodutibilidade

Os scripts, critérios de seleção, prompts, configurações experimentais e procedimentos de cálculo das métricas serão versionados e documentados.

O processamento dos dados será realizado deterministicamente por scripts Python. A interpretação científica dos resultados será de responsabilidade exclusiva dos pesquisadores.

## Pesquisadores

- Carlos Eduardo Teixeira Alves
- Carlos Eduardo Alves de Almeida

## Orientação

Profa. Carla Ilane Moreira Bezerra.

## Situação do projeto

Implementação experimental em desenvolvimento.
