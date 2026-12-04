# Critérios de construção do contexto experimental

## Condição A — Método isolado

A entrada contém exclusivamente o trecho de código
correspondente ao método identificado pelo MLCQ,
preservando o código-fonte da revisão original.

## Condição B — Método contextualizado

A entrada contém:

- A classe proprietária completa do método investigado;
- As declarações de membros externos diretamente
  referenciados pelo método, disponíveis no próprio
  repositório e na mesma revisão.

O método investigado não deve ser duplicado.

## Critérios de recuperação

- Preservar o código-fonte original.
- Utilizar o commit indicado pelo MLCQ.
- Recuperar métodos, campos, constantes e construtores
  diretamente referenciados.
- Considerar membros herdados quando aplicável.
- Não duplicar declarações já presentes na classe.
- Não recuperar dependências de maneira recursiva.
- Registrar referências que não puderem ser resolvidas.

## Delimitação das dependências externas

Não serão incluídas declarações provenientes de
bibliotecas externas ao repositório original,
incluindo a biblioteca padrão Java e frameworks.

Essas dependências deverão ser documentadas nos
registros de revisão dos casos.

Essa delimitação busca padronizar a construção
do contexto e garantir sua reprodutibilidade.

## Critérios de elegibilidade

Um caso será considerado elegível após:

- Confirmação da correspondência com o método do MLCQ;
- Validação da integridade dos códigos recuperados;
- Identificação da classe proprietária;
- Revisão das referências externas;
- Verificação da ausência de rótulos de referência
  nas entradas experimentais;
- Verificação do limite de entrada comum aos modelos.

## Revisão humana

Os pesquisadores deverão revisar os contextos antes
da execução das consultas experimentais.

As decisões de inclusão e exclusão não poderão
ser fundamentadas nas respostas produzidas pelas LLMs.
