"""Calcula metricas descritivas pareadas das etapas piloto e principal."""
import argparse
import csv
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PLATAFORMAS = ('chatgpt', 'gemini', 'claude')
SMELLS = ('feature_envy', 'long_method')
CONDICOES = ('A', 'B')


def ler_csv(caminho, campos):
    with caminho.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo)
        if not set(campos) <= set(leitor.fieldnames or []):
            raise ValueError(f'Colunas ausentes em {caminho}')
        return list(leitor)


def indexar(linhas, *campos):
    indice = {}
    for linha in linhas:
        chave = tuple(linha[c] for c in campos)
        if any(not c for c in chave) or chave in indice:
            raise ValueError(f'Chave vazia ou duplicada: {chave}')
        indice[chave] = linha
    return indice


def dividir(numerador, denominador):
    return numerador / denominador if denominador else None


def diferenca(b, a):
    return b - a if a is not None and b is not None else None


def classificacao(rotulo, predito):
    return {(1, 1): 'vp', (0, 0): 'vn', (0, 1): 'fp', (1, 0): 'fn'}[rotulo, predito]


def metricas(pares, condicao):
    contagem = Counter(classificacao(p['rotulo'], p[condicao]) for p in pares)
    vp, vn, fp, fn = (contagem[k] for k in ('vp', 'vn', 'fp', 'fn'))
    precisao = dividir(vp, vp + fp)
    recall = dividir(vp, vp + fn)
    # Forma harmonica; denominador zero ou componente indefinido permanece indefinido.
    f1 = (dividir(2 * precisao * recall, precisao + recall)
          if precisao is not None and recall is not None else None)
    return dict(vp=vp, vn=vn, fp=fp, fn=fn, fpr=dividir(fp, fp + vn),
                precisao=precisao, recall=recall, f1=f1,
                n_negativos=fp + vn, n_positivos=vp + fn)


def motivo_resposta(resposta):
    if resposta is None:
        return 'consulta_ausente'
    if resposta['status'] != 'concluida':
        return 'consulta_nao_concluida'
    if resposta['formato'] not in ('original', 'normalizado'):
        return 'resposta_' + (resposta['formato'] or 'sem_formato')
    if resposta['present'] not in ('0', '1'):
        return 'predicao_invalida'
    if not resposta['modelo'].strip() or not resposta['modo'].strip():
        return 'configuracao_ausente'
    return ''


def calcular(raiz, respostas, etapa="principal"):
    if etapa not in ("piloto", "principal"):
        raise ValueError("Etapa invalida")
    por_estrato = 1 if etapa == "piloto" else 5
    total_casos = 4 * por_estrato
    previstos_smell = 2 * por_estrato
    pasta = raiz / 'dados/amostras'
    rotulos = indexar(ler_csv(raiz / 'dados/processados/casos_consolidados.csv',
                             ['caso_id', 'rotulo_referencia', 'smell']), 'caso_id')
    prompts = indexar(ler_csv(pasta / f'registro_prompts_{etapa}.csv',
                             ['identificador', 'condicao', 'caso_id', 'smell', 'arquivo_prompt']),
                      'identificador', 'condicao')
    plano = indexar(ler_csv(pasta / f'plano_consultas_{etapa}.csv',
                           ['consulta_id', 'plataforma', 'identificador', 'condicao', 'repeticao', 'arquivo_prompt']), 'consulta_id')
    dados = indexar(ler_csv(respostas, ['consulta_id', 'plataforma', 'identificador', 'condicao',
                                      'repeticao', 'modelo', 'modo', 'status', 'formato', 'present', 'motivo']), 'consulta_id')
    if etapa == 'principal':
        amostra = indexar(ler_csv(pasta / 'amostra_principal.csv', ['caso_id', 'estrato']), 'caso_id')
    else:
        amostra = {(p['caso_id'],): {} for p in prompts.values()}
    normalizar = lambda s: s.strip().lower().replace(' ', '_')
    estratos = Counter()
    casos = {}
    for (cid,), item in amostra.items():
        if (cid,) not in rotulos:
            raise ValueError(f'Rotulo ausente: {cid}')
        r = rotulos[(cid,)]
        s = normalizar(r['smell'])
        if s not in SMELLS or r['rotulo_referencia'] not in ('0', '1'):
            raise ValueError(f'Rotulo ou smell invalido: {cid}')
        y = int(r['rotulo_referencia'])
        estrato = f"{s}_{'positivo' if y else 'negativo'}"
        if etapa == 'principal' and item['estrato'] != estrato:
            raise ValueError(f'Estrato divergente: {cid}')
        estratos[estrato] += 1
        casos[cid] = (s, y)
    if estratos != {f'{s}_{r}': por_estrato for s in SMELLS for r in ('positivo', 'negativo')}:
        raise ValueError(f'Amostra {etapa} deve ter {por_estrato} caso(s) por estrato.')
    mapa = {}
    for (ident, cond), p in prompts.items():
        cid = p['caso_id']
        if cond not in CONDICOES or cid not in casos or normalizar(p['smell']) != casos[cid][0]:
            raise ValueError(f'Prompt fora da amostra ou inconsistente: {ident}/{cond}')
        if ident in mapa and mapa[ident] != cid:
            raise ValueError(f'Identificador aponta para casos diferentes: {ident}')
        mapa[ident] = cid
    if len(mapa) != total_casos or set(mapa.values()) != set(casos) or set(prompts) != {(i,c) for i in mapa for c in CONDICOES}:
        raise ValueError(f'Mapa dos {2 * total_casos} prompts incompleto ou inconsistente.')
    consultas = indexar(plano.values(), 'plataforma', 'identificador', 'condicao')
    esperadas = {(p,i,c) for p in PLATAFORMAS for i in mapa for c in CONDICOES}
    if etapa == 'piloto':
        esperadas = {k for k in esperadas if k[0] != 'claude' or k[1] == 'P01'}
    if set(consultas) != esperadas:
        raise ValueError(f'Plano deve conter as {len(esperadas)} combinacoes previstas.')
    if set(dados) - set(plano):
        raise ValueError(f'Respostas com consultas fora do plano {etapa}.')
    for chave, p in consultas.items():
        if p['repeticao'] != '1' or p['arquivo_prompt'] != prompts[chave[1:]]['arquivo_prompt']:
            raise ValueError(f'Consulta inconsistente: {chave}')
        r = dados.get((p['consulta_id'],))
        if r and any(r[k] != p[k] for k in ('plataforma','identificador','condicao','repeticao')):
            raise ValueError(f'Metadados divergentes: {p["consulta_id"]}')
    tabelas = {k: [] for k in ('metricas_por_condicao','comparacao_condicoes','transicoes_pareadas','perdas_pareamento')}
    for plataforma in PLATAFORMAS:
        # Configuracao unica por plataforma; divergencias exigem revisao humana.
        configs = {(r['modelo'].strip(), r['modo'].strip()) for r in dados.values()
                   if r['plataforma'] == plataforma and r['modelo'].strip() and r['modo'].strip()}
        if len(configs) > 1:
            raise ValueError(f'Configuracoes divergentes em {plataforma}: {sorted(configs)}')
        modelo, modo = next(iter(configs), ('', ''))
        for smell in SMELLS:
            base = dict(plataforma=plataforma, modelo=modelo, modo=modo, smell=smell)
            pares = []
            perdas = Counter()
            nao_previstos = 0
            for ident, cid in mapa.items():
                s, y = casos[cid]
                if s != smell:
                    continue
                ids = {c: consultas.get((plataforma,ident,c), {}).get('consulta_id','') for c in CONDICOES}
                rs = {c: dados.get((ids[c],)) for c in CONDICOES}
                motivos = {c: motivo_resposta(rs[c]) if ids[c] else 'nao_prevista_no_plano' for c in CONDICOES}
                if any(motivos.values()):
                    if not any(ids.values()):
                        nao_previstos += 1
                    perdas.update(c for c in CONDICOES if ids[c] and motivos[c])
                    tabelas['perdas_pareamento'].append(dict(**base, identificador=ident, caso_id=cid,
                        rotulo_referencia=y, consulta_a=ids['A'], consulta_b=ids['B'],
                        motivo_a=motivos['A'], motivo_b=motivos['B'],
                        detalhe_a=(rs['A'] or {}).get('motivo',''), detalhe_b=(rs['B'] or {}).get('motivo','')))
                    continue
                pares.append(dict(rotulo=y, A=int(rs['A']['present']), B=int(rs['B']['present'])))
            resumo = dict(**base, n_casos_amostra=previstos_smell, n_pares_nao_previstos=nao_previstos,
                          n_previstos=previstos_smell-nao_previstos, n_pares_validos=len(pares),
                          n_pares_perdidos=previstos_smell-nao_previstos-len(pares), n_perdas_a=perdas['A'], n_perdas_b=perdas['B'])
            a,b = (metricas(pares,c) for c in CONDICOES)
            for c,m in zip(CONDICOES,(a,b)):
                tabelas['metricas_por_condicao'].append(dict(**resumo, condicao=c, **m))
            comp = dict(resumo)
            for k in ('vp','vn','fp','fn','fpr','precisao','recall','f1'):
                comp.update({f'{k}_a':a[k], f'{k}_b':b[k]})
                d = diferenca(b[k],a[k])
                if k == 'fpr':
                    comp['delta_fpr_pp'] = None if d is None else 100*d
                else:
                    comp[f'delta_{k}'] = d
            tabelas['comparacao_condicoes'].append(comp)
            t = Counter((p['A'],p['B']) for p in pares if p['rotulo']==0)
            tabelas['transicoes_pareadas'].append(dict(**resumo, n_negativos=a['n_negativos'],
                fp_vn=t[1,0], vn_fp=t[0,1], fp_fp=t[1,1], vn_vn=t[0,0]))
    return tabelas


CAMPOS_PERDAS = 'plataforma modelo modo smell identificador caso_id rotulo_referencia consulta_a consulta_b motivo_a motivo_b detalhe_a detalhe_b'.split()


def salvar(tabelas, destino):
    destino.mkdir(parents=True, exist_ok=False)
    for nome, linhas in tabelas.items():
        campos = list(linhas[0]) if linhas else CAMPOS_PERDAS
        with (destino / f'{nome}.csv').open('x', encoding='utf-8-sig', newline='') as f:
            escritor = csv.DictWriter(f, fieldnames=campos)
            escritor.writeheader()
            escritor.writerows({k: 'indefinida' if v is None else v for k,v in r.items()} for r in linhas)
        print(f'{nome}.csv: {len(linhas)} registros')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--etapa', choices=['piloto', 'principal'], default='principal')
    parser.add_argument('--respostas', type=Path, required=True)
    parser.add_argument('--destino', type=Path, required=True)
    args = parser.parse_args()
    try:
        salvar(calcular(RAIZ, args.respostas, args.etapa), args.destino)
    except (OSError, ValueError, KeyError) as erro:
        parser.exit(1, f'ERRO: {erro}\n')
