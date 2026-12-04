"""Gera entradas preliminares da amostra principal sem alterar o piloto."""
import csv
import json
import random
from collections import Counter
from string import Template
import gerar_prompts as base
from extrair_contexto import PARSER, TIPOS_METODO, percorrer_arvore, obter_nome, obter_texto

PASTA = base.RAIZ / 'dados' / 'amostras'
LIMITE = 100_000
PLATAFORMAS = ('chatgpt', 'gemini', 'claude')


def assinatura(caso):
    pasta = base.DIRETORIO_CODIGO / caso
    meta = json.loads(base.carregar_texto(pasta / 'metadados_contexto.json'))
    codigo = (pasta / 'arquivo_original.java').read_bytes().decode('utf-8-sig').encode('utf-8')
    alvo = meta['metodo']
    nos = [n for n in percorrer_arvore(PARSER.parse(codigo).root_node)
           if n.type in TIPOS_METODO and obter_nome(n, codigo) == alvo['nome']
           and n.start_point.row + 1 == alvo['linha_inicial']
           and n.end_point.row + 1 == alvo['linha_final']]
    if len(nos) != 1:
        raise ValueError(f'{caso}: declaracao do metodo ausente ou ambigua')
    parametros = nos[0].child_by_field_name('parameters')
    if parametros is None:
        raise ValueError(f'{caso}: parametros nao encontrados')
    return alvo['nome'] + ' '.join(obter_texto(parametros, codigo).split())


def carregar_casos():
    with (PASTA / 'amostra_principal.csv').open(encoding='utf-8-sig', newline='') as f:
        linhas = list(csv.DictReader(f))
    estratos = {f'{s}_{r}' for s in base.DEFINICOES for r in ('positivo', 'negativo')}
    if len(linhas) != 20 or len({l['caso_id'] for l in linhas}) != 20 or Counter(l['estrato'] for l in linhas) != {e: 5 for e in estratos}:
        raise ValueError('Amostra principal invalida')
    pilotos = {c['id'] for c in base.CASOS_PILOTO}
    if pilotos.intersection(l['caso_id'] for l in linhas):
        raise ValueError('Caso piloto na amostra principal')
    linhas.sort(key=lambda l: l['caso_id'])
    random.Random(42).shuffle(linhas)
    casos = []
    for i, l in enumerate(linhas, 1):
        cid = l['caso_id']
        smell = l['estrato'].rsplit('_', 1)[0]
        if not cid.endswith('_' + smell):
            raise ValueError(f'Estrato divergente: {cid}')
        casos.append(dict(id=cid, identificador=f'M{i:02}', smell=smell, assinatura=assinatura(cid)))
    return casos


def plano_consultas(casos):
    plano = []
    for im, plataforma in enumerate(PLATAFORMAS):
        ordem = 0
        for ic, caso in enumerate(casos):
            ident = caso['identificador']
            for cond in ('A', 'B') if (im + ic) % 2 == 0 else ('B', 'A'):
                ordem += 1
                plano.append(dict(consulta_id=f'{plataforma}_{ident}_{cond}_R01', plataforma=plataforma,
                    identificador=ident, condicao=cond, repeticao=1, ordem=ordem,
                    arquivo_prompt=f'prompts/principal/{ident}/condicao_{cond.lower()}.txt', status='pendente_validacao'))
    return plano


def main():
    if (PASTA / 'registro_coleta_principal.csv').exists() or any((base.RAIZ / 'respostas' / 'principal').rglob('*.txt')):
        raise ValueError('Coleta principal ja possui registro ou respostas. Nao sobrescrever entradas.')
    casos = carregar_casos()
    base.DIRETORIO_PROMPTS = base.RAIZ / 'prompts' / 'principal'
    template = Template(base.carregar_texto(base.ARQUIVO_TEMPLATE))
    # Verifica todas as entradas antes de gravar os prompts.
    for caso in casos:
        pasta = base.DIRETORIO_CODIGO / caso['id']
        metodo = base.carregar_texto(pasta / 'metodo_isolado.java')
        a = base.carregar_texto(pasta / 'condicao_a.txt')
        b = base.carregar_texto(pasta / 'condicao_b.txt')
        revisao = json.loads(base.carregar_texto(pasta / 'revisao_referencias.json'))
        if revisao['caso_id'] != caso['id'] or a != metodo or metodo.strip() not in b:
            raise ValueError(f'Contexto inconsistente: {caso["id"]}')
        smell = base.DEFINICOES[caso['smell']]
        for cond, codigo in [('A', a), ('B', b)]:
            prompt = template.substitute(code_smell=smell['nome'], definicao_smell=smell['definicao'], assinatura_metodo=caso['assinatura'], codigo=codigo)
            if len(prompt) > LIMITE:
                raise ValueError(f'{caso["id"]} {cond}: {len(prompt)} caracteres; excede {LIMITE}')
    registros = [r for c in casos for r in base.gerar_prompts_caso(c, template)]
    plano = plano_consultas(casos)
    coleta = [{**r, 'modelo':'', 'modo':'', 'pesquisador':'', 'data_hora':'',
              'arquivo_resposta':f'respostas/principal/{r["plataforma"]}/{r["consulta_id"]}.txt', 'observacoes':''} for r in plano]
    base.salvar_csv(PASTA / 'registro_prompts_principal.csv', registros)
    base.salvar_csv(PASTA / 'plano_consultas_principal.csv', plano)
    base.salvar_csv(PASTA / 'registro_coleta_principal_preliminar.csv', coleta)
    print('\n=== RESUMO PRINCIPAL ===')
    print(f'Casos: {len(casos)} | Prompts: {len(registros)} | Consultas: {len(plano)}')
    for p in PLATAFORMAS:
        print(f'{p}: {sum(r["plataforma"] == p for r in plano)} consultas')
    print(f'Maior prompt: {max(r["caracteres_prompt"] for r in registros)} caracteres')
    print('Registro de coleta PRELIMINAR: ainda nao liberado para a interface.')


if __name__ == '__main__':
    main()
