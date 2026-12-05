"""Valida respostas coletadas sem modificar os arquivos originais."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def interpretar(texto):
    def carregar(valor):
        def sem_duplicatas(pares):
            resultado = {}
            for chave, item in pares:
                if chave in resultado:
                    raise ValueError('Chave JSON duplicada')
                resultado[chave] = item
            return resultado
        return json.loads(valor, object_pairs_hook=sem_duplicatas)

    texto = texto.strip()
    try:
        dados = carregar(texto)
        formato = 'original'
    except json.JSONDecodeError:
        # Remover apenas um bloco Markdown que envolva toda a resposta.
        bloco = re.fullmatch(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```[ \t]*',
                             texto, flags=re.I | re.S)
        if bloco:
            texto = bloco.group(1)
        # Entidades de espaco apenas no inicio das linhas, fora dos valores.
        texto = re.sub(r'(?m)^[ \t]*(?:&#x20;|&#32;|&nbsp;)+[ \t]*', ' ', texto,
                       flags=re.I)
        # Escape de quebra de linha apos delimitador ou aspas de fechamento.
        texto = re.sub(r'([{},\[\]"])\\[ \t]*\r?\n', r'\1\n', texto)
        dados = carregar(texto)
        formato = 'normalizado'

    if (not isinstance(dados, dict)
            or set(dados) != {'present', 'justification'}
            or type(dados['present']) is not bool
            or not isinstance(dados['justification'], str)
            or not dados['justification'].strip()):
        raise ValueError('Estrutura JSON invalida')
    return dados, formato


def processar(raiz, etapa):
    registro = raiz / 'dados' / 'amostras' / f'registro_coleta_{etapa}.csv'
    destino = raiz / 'resultados' / etapa / 'respostas_processadas.csv'
    with registro.open(encoding='utf-8-sig', newline='') as f:
        linhas = list(csv.DictReader(f))
    ids = [r['consulta_id'] for r in linhas]
    if len(ids) != len(set(ids)):
        raise ValueError('Consultas duplicadas no registro')
    if not linhas:
        raise ValueError('Registro vazio')

    saida = []
    for r in linhas:
        item = {k: r.get(k, '') for k in (
            'consulta_id', 'plataforma', 'identificador', 'condicao',
            'repeticao', 'modelo', 'modo', 'pesquisador', 'data_hora',
            'arquivo_resposta', 'status')}
        item.update(formato='', present='', justification='',
                    sha256_resposta='', motivo='')
        if r['status'] != 'concluida':
            item.update(formato='nao_processada', motivo='Consulta nao concluida')
        else:
            try:
                caminho = raiz / r['arquivo_resposta']
                bruto = caminho.read_bytes()
                digest = hashlib.sha256(bruto).hexdigest()
                item['sha256_resposta'] = digest
                if r.get('sha256_resposta') and r['sha256_resposta'] != digest:
                    raise ValueError('Hash da resposta divergente')
                dados, formato = interpretar(bruto.decode('utf-8-sig'))
                item.update(formato=formato,
                            present=int(dados['present']),
                            justification=dados['justification'])
            except (OSError, ValueError) as erro:
                item.update(formato='invalida', motivo=str(erro))
        saida.append(item)
        print(f"{item['consulta_id']}: {item['formato']}")

    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open('w', encoding='utf-8-sig', newline='') as f:
        escritor = csv.DictWriter(f, fieldnames=list(saida[0]))
        escritor.writeheader()
        escritor.writerows(saida)
    print('\n=== RESUMO ===')
    for formato in ('original', 'normalizado', 'invalida', 'nao_processada'):
        print(f'{formato}: {sum(r["formato"] == formato for r in saida)}')
    print(f'Arquivo: {destino.relative_to(raiz)}')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        '--etapa',
        choices=['piloto', 'principal'],
        default='piloto'
    )

    parser.add_argument(
        '--raiz',
        type=Path,
        default=RAIZ,
        help='Diretorio raiz dos dados da coleta'
    )

    args = parser.parse_args()

    processar(args.raiz.resolve(), args.etapa)
