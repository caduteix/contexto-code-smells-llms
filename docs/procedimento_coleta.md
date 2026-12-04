# Procedimento de Coleta Experimental

## 1. Objetivo da pesquisa

A pesquisa investiga a influência da disponibilização
de contexto adicional de código na ocorrência de
falsos positivos na detecção de code smells por
modelos de linguagem de grande escala (LLMs).

Serão investigados dois tipos de code smells:

- Feature Envy: ocorre quando um método apresenta
  interesse excessivo em dados ou funcionalidades
  de outra classe.

- Long Method: ocorre quando um método apresenta
  tamanho excessivo em relação à sua responsabilidade,
  dificultando sua compreensão e manutenção.

## 2. Condições experimentais

Cada caso será analisado em duas condições distintas.

### Condição A — Método isolado

A LLM recebe exclusivamente o código-fonte do
método investigado, sem informações adicionais
sobre a classe à qual ele pertence.

### Condição B — Método contextualizado

A LLM recebe o mesmo método acompanhado de:

- Código completo da classe proprietária;
- Declarações de membros externos diretamente
  referenciados pelo método, quando recuperáveis
  no repositório e na revisão original.

Dependências externas ao repositório não são
incluídas, conforme a delimitação experimental.

As instruções fornecidas à LLM são idênticas nas
duas condições. A única diferença planejada é
a quantidade de contexto disponibilizado.

O objetivo é verificar se o contexto adicional
influencia a classificação produzida pelo modelo.

## 3. Modelos avaliados

Os modelos selecionados inicialmente são:

- ChatGPT: GPT-6.2;
- Gemini: modelo selecionado para o experimento;
- Claude: Claude Sonnet 5.5.

Os nomes exatos, versões e modos disponíveis
nas interfaces deverão ser confirmados e registrados
antes da execução das consultas.

Não alterar o modelo ou modo durante a coleta.

## 4. Organização do experimento

### 4.1. Amostra piloto

O piloto tem como objetivo validar:

- A adequação dos prompts;
- O formato das respostas;
- A capacidade de entrada dos modelos;
- A viabilidade operacional da coleta;
- O procedimento de armazenamento das respostas.

Serão utilizados quatro casos:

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

O Claude será avaliado no piloto apenas no caso
P01, por apresentar o maior volume de contexto
entre os casos piloto e devido às limitações
de utilização da plataforma gratuita.

Os resultados do piloto não serão incluídos
nas métricas do experimento principal.

### 4.2. Experimento principal

O experimento principal será composto por
20 pares método-smell, distribuídos igualmente
entre os dois tipos de code smells e os rótulos
positivos e negativos do dataset.

Cada caso será avaliado nas duas condições
experimentais pelos três modelos.

Total planejado:

20 casos x 2 condições x 3 modelos = 120 consultas.

Inicialmente será utilizada uma repetição por
condição, sujeita à validação do piloto.

## 5. Organização dos arquivos

Os prompts são gerados automaticamente por scripts
Python, não sendo necessário elaborá-los manualmente.

### Prompts do piloto

prompts/piloto/
    P01/
        condicao_a.txt
        condicao_b.txt
    P02/
        condicao_a.txt
        condicao_b.txt
    P03/
        condicao_a.txt
        condicao_b.txt
    P04/
        condicao_a.txt
        condicao_b.txt

Cada arquivo contém o prompt completo que deverá
ser enviado à LLM.

### Registro de coleta

dados/amostras/registro_coleta_piloto.csv

Esse arquivo informa:

- Qual plataforma utilizar;
- Qual caso analisar;
- Qual condição executar;
- Qual prompt enviar;
- A ordem das consultas;
- Onde armazenar cada resposta.

### Respostas

respostas/piloto/
    chatgpt/
    gemini/
    claude/

As respostas serão armazenadas individualmente,
utilizando os nomes definidos no registro de coleta.

## 6. Configuração das plataformas

Antes de iniciar as consultas:

- Selecionar o modelo definido para a pesquisa;
- Manter o mesmo modo de execução;
- Desativar memória e personalização, quando possível;
- Desativar pesquisa na internet, quando possível;
- Não utilizar ferramentas adicionais;
- Iniciar uma nova conversa para cada consulta;
- Não utilizar projetos com instruções personalizadas.

Caso alguma configuração não possa ser controlada,
registrar essa limitação.

## 7. Procedimento de execução

Para cada consulta:

1. Abrir o arquivo de registro de coleta.
2. Identificar a próxima consulta da plataforma.
3. Abrir o arquivo indicado em arquivo_prompt.
4. Conferir se os caracteres estão legíveis.
5. Copiar integralmente o conteúdo do arquivo.
6. Abrir uma nova conversa na LLM selecionada.
7. Conferir o modelo e o modo de execução.
8. Colar e enviar o prompt sem modificações.
9. Aguardar a resposta completa.
10. Copiar integralmente a resposta recebida.
11. Salvar a resposta no arquivo indicado em
    arquivo_resposta, utilizando UTF-8.
12. Preencher os dados de execução no registro.
13. Prosseguir para a próxima consulta.

## 8. Exemplo de execução

Considere a consulta:

chatgpt_P01_A_R01

Significado:

- chatgpt: plataforma utilizada;
- P01: identificador do caso piloto;
- A: condição de método isolado;
- R01: primeira repetição.

O pesquisador deverá abrir:

prompts/piloto/P01/condicao_a.txt

Copiar todo o conteúdo e enviar ao ChatGPT
em uma nova conversa.

A resposta deverá ser salva em:

respostas/piloto/chatgpt/chatgpt_P01_A_R01.txt

Para executar a condição B, deverá ser aberta
outra conversa, independente da anterior.

## 9. Formato esperado das respostas

As LLMs serão instruídas a retornar um objeto JSON
contendo dois campos:

{
    "present": true,
    "justification": "Justificativa da classificação."
}

O campo present representa a classificação:

- true: a LLM identificou a presença do code smell;
- false: a LLM identificou a ausência do code smell.

O campo justification contém a justificativa
apresentada pelo modelo.

Esse JSON é apenas um exemplo de formato.
Não representa a resposta esperada de nenhum caso.

A resposta original deverá ser preservada mesmo
quando não estiver no formato solicitado.

Não corrigir, resumir ou reescrever a resposta.

## 10. Preenchimento do registro de coleta

| Campo | Descrição |
|---|---|
| consulta_id | Identificador único da consulta |
| plataforma | Plataforma utilizada |
| identificador | Identificador do caso |
| condicao | Condição A ou B |
| repeticao | Número da repetição |
| ordem | Ordem planejada de execução |
| arquivo_prompt | Caminho do prompt |
| modelo | Nome exato do modelo utilizado |
| modo | Modo de execução selecionado |
| pesquisador | Responsável pela consulta |
| data_hora | Data e horário da execução |
| arquivo_resposta | Caminho da resposta |
| status | Situação da consulta |
| observacoes | Falhas e ocorrências relevantes |

Exemplo de data e horário:

2026-12-04T15:30:00-03:00

Status disponíveis:

- pendente_validacao: ainda não liberada;
- pendente: liberada, mas não executada;
- concluida: resposta recebida e armazenada;
- falha_execucao: erro que impediu a consulta;
- limite_utilizacao: limite da plataforma atingido.

O status concluida não significa que a
classificação está correta, apenas que uma
resposta foi recebida e armazenada.

## 11. Tratamento de falhas

Caso ocorra algum problema:

- Registrar a ocorrência no campo observacoes;
- Preservar qualquer resposta recebida;
- Não trocar de modelo;
- Não alterar ou reduzir o prompt;
- Não substituir o caso por iniciativa própria;
- Comunicar a ocorrência aos pesquisadores.

Caso o limite gratuito seja atingido, interromper
a coleta naquela plataforma até que seja possível
continuar utilizando o mesmo modelo.

Eventuais novas tentativas deverão ser registradas
separadamente, preservando as tentativas anteriores.

## 12. Restrições metodológicas

Durante a coleta, o pesquisador não deverá:

- Modificar as instruções dos prompts;
- Informar os rótulos de referência do MLCQ;
- Enviar informações adicionais às LLMs;
- Reutilizar conversas anteriores;
- Solicitar correções das classificações;
- Escolher respostas com base em sua qualidade;
- Descartar respostas consideradas incorretas;
- Alterar a ordem planejada das consultas;
- Utilizar IA para interpretar os resultados.

## 13. Processamento e análise

Após a coleta, scripts Python serão responsáveis
por validar as respostas, extrair as classificações
e compará-las com os rótulos de referência do MLCQ.

Serão calculadas métricas como:

- Falsos positivos;
- Taxa de falsos positivos;
- Precisão;
- Recall;
- F1-score;
- Matriz de confusão.

A interpretação dos resultados será realizada
pelos pesquisadores, sem utilização de IA
para a análise dos dados.
