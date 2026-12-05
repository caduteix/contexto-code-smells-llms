"""Consolida registros da coleta principal em uma pasta nova, sem alterar as fontes."""
import argparse
import csv
import hashlib
import shutil
from pathlib import Path
from collections import Counter

RAIZ = Path(__file__).resolve().parents[1]
REGISTRO = Path('dados/amostras/registro_coleta_principal.csv')
PLANO = Path('dados/amostras/plano_consultas_principal.csv')
FIXOS = 'consulta_id plataforma identificador condicao repeticao ordem arquivo_prompt'.split()
CAMPOS = FIXOS + 'arquivo_resposta modelo modo pesquisador data_hora status observacoes url_conversa sha256_prompt sha256_resposta'.split()
PENDENTES = {'pendente', 'pendente_validacao'}
STATUS = PENDENTES | {'concluida', 'falha_execucao', 'limite_utilizacao'}


def ler(caminho, obrigatorios):
    with caminho.open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f)
        if not set(obrigatorios).issubset(leitor.fieldnames or []):
            raise ValueError(f'Colunas ausentes: {caminho}')
        if len(leitor.fieldnames) != len(set(leitor.fieldnames)):
            raise ValueError(f'Colunas duplicadas: {caminho}')
        linhas = {}
        for r in leitor:
            if None in r or any(v is None for v in r.values()):
                raise ValueError(f'Linha malformada: {caminho}')
            chave = r['consulta_id']
            if not chave or chave in linhas:
                raise ValueError(f'ID vazio ou duplicado: {caminho}')
            linhas[chave] = r
        if not linhas:
            raise ValueError(f'Registro vazio: {caminho}')
        return linhas


def seguro(raiz, relativo):
    p = (raiz / relativo).resolve()
    if not p.is_relative_to(raiz.resolve()):
        raise ValueError(f'Caminho fora da fonte: {relativo}')
    return p


def hash_bytes(b):
    return hashlib.sha256(b).hexdigest()


def consolidar(raiz, fontes, destino):
    if destino.exists():
        raise ValueError(f'Destino ja existe: {destino}')
    plano = ler(raiz / PLANO, FIXOS)
    if len(plano) != 120:
        raise ValueError('Esperadas 120 consultas no plano principal.')
    registros = [ler(f / REGISTRO, CAMPOS[:-3]) for f in fontes]
    for fonte, registro in zip(fontes, registros):
        if set(registro) != set(plano):
            raise ValueError(f'IDs divergentes do plano: {fonte}')
    saida, arquivos, conflitos = [], {}, []
    for chave, previsto in plano.items():
        candidatos = []
        for fonte, registro in zip(fontes, registros):
            r = {k: registro[chave].get(k, '') for k in CAMPOS}
            try:
                if any(r[k] != previsto[k] for k in FIXOS):
                    raise ValueError('Metadados divergentes do plano')
                esperado = f"respostas/principal/{r['plataforma']}/{chave}.txt"
                if r['arquivo_resposta'] != esperado or r['status'] not in STATUS:
                    raise ValueError('Caminho ou status invalido')
                p = seguro(fonte, esperado)
                bruto = p.read_bytes() if p.is_file() else None
                if r['status'] in PENDENTES:
                    if bruto is not None or any(r[k] for k in ('modelo','modo','pesquisador','data_hora','sha256_resposta','sha256_prompt')):
                        raise ValueError('Consulta pendente com dados de execucao')
                else:
                    if not all(r[k].strip() for k in ('modelo','modo','pesquisador','data_hora')):
                        raise ValueError('Metadados de execucao ausentes')
                    if r['status'] == 'concluida' and not bruto:
                        raise ValueError('Resposta concluida ausente ou vazia')
                    if bruto is not None and r['sha256_resposta'] != hash_bytes(bruto):
                        raise ValueError('Hash da resposta ausente ou divergente')
                    if bruto is None and r['sha256_resposta']:
                        raise ValueError('Hash registrado sem resposta')
                    prompt = seguro(raiz, previsto['arquivo_prompt']).read_bytes()
                    if r['sha256_prompt'] != hash_bytes(prompt):
                        raise ValueError('Hash do prompt ausente ou divergente')
                candidatos.append((r, bruto))
            except (ValueError, OSError) as e:
                conflitos.append((chave, str(fonte), str(e)))
        if len(candidatos) != len(fontes):
            continue
        ativos = [(r,b) for r,b in candidatos if r['status'] not in PENDENTES]
        escolhido = ativos[0] if ativos else candidatos[0]
        if any(item != escolhido for item in ativos):
            conflitos.append((chave, 'multiplas fontes', 'Registros executados divergentes; revisar manualmente'))
            continue
        r, bruto = escolhido
        saida.append(r)
        if bruto is not None:
            arquivos[r['arquivo_resposta']] = bruto
    if conflitos:
        for chave, fonte, motivo in conflitos:
            print(f'CONFLITO {chave} | {fonte} | {motivo}')
        raise ValueError(f'{len(conflitos)} ocorrencias; nenhuma consolidacao gravada.')
    destino.mkdir(parents=True, exist_ok=False)
    try:
        for relativo, bruto in arquivos.items():
            p = seguro(destino, relativo)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('xb') as f:
                f.write(bruto)
        p = destino / REGISTRO
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('x', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS)
            w.writeheader()
            w.writerows(saida)
    except Exception:
        shutil.rmtree(destino)
        raise
    print('Consultas:', len(saida))
    print('Status:', dict(Counter(r['status'] for r in saida)))
    print('Respostas preservadas:', len(arquivos))
    print('Destino:', destino)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fontes', nargs='+', type=Path, required=True)
    p.add_argument('--destino', type=Path, required=True)
    args = p.parse_args()
    try:
        consolidar(RAIZ, [f.resolve() for f in args.fontes], args.destino.resolve())
    except (ValueError, OSError) as e:
        p.exit(1, f'ERRO: {e}\n')
