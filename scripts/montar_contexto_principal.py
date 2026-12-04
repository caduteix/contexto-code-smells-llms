"""Reutiliza a montagem existente, restrita a amostra principal."""
import pandas as pd
import montar_contexto as base

def main():
    pasta=base.DIRETORIO_AMOSTRAS
    base.CAMINHO_CONFIGURACAO=pasta/'referencias_principal.json'
    base.CAMINHO_SAIDA=pasta/'registro_montagem_contexto_principal.csv'
    amostra=pd.read_csv(pasta/'amostra_principal.csv',dtype=str)
    ids=amostra['caso_id'].tolist()
    if len(ids)!=20 or len(set(ids))!=20 or sorted(amostra.groupby('estrato').size().tolist())!=[5,5,5,5]:
        raise ValueError('Amostra invalida')
    config=base.carregar_configuracao()
    if any(r['caso'] not in ids for r in config): raise ValueError('Referencia fora da amostra')
    recuperacoes=base.carregar_recuperacoes()
    registros=[base.montar_caso(base.DIRETORIO_CODIGO/caso,config,recuperacoes) for caso in ids]
    base.salvar_registros(registros)
    base.exibir_resumo(registros)

if __name__=='__main__': main()
