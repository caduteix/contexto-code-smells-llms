from pathlib import Path
import hashlib
import json
import random
import platform

import pandas as pd


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

CAMINHO_CASOS = (
    RAIZ_PROJETO
    / "dados"
    / "processados"
    / "casos_consolidados.csv"
)

DIRETORIO_SAIDA = (
    RAIZ_PROJETO / "dados" / "amostras"
)

SEMENTE_ALEATORIA = 42

CASOS_POR_ESTRATO = 5

CASOS_PILOTO_POR_ESTRATO = 1

SMELLS_INVESTIGADOS = [
    "feature envy",
    "long method",
]

ROTULOS_REFERENCIA = [0, 1]

COLUNAS_OBRIGATORIAS = {
    "caso_id",
    "sample_id",
    "smell",
    "rotulo_referencia",
    "repository",
    "commit_hash",
    "path",
    "start_line",
    "end_line",
}


# ==========================================================
# CARREGAMENTO E VALIDAÇÃO
# ==========================================================


def carregar_casos(caminho: Path) -> pd.DataFrame:
    """Carrega os casos consolidados do MLCQ."""

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {caminho}"
        )

    return pd.read_csv(
        caminho,
        encoding="utf-8",
        dtype=str,
    )


def validar_casos(casos: pd.DataFrame) -> None:
    """Valida os casos utilizados na amostragem."""

    colunas_ausentes = (
        COLUNAS_OBRIGATORIAS - set(casos.columns)
    )

    if colunas_ausentes:
        raise ValueError(
            f"Colunas obrigatórias ausentes: "
            f"{sorted(colunas_ausentes)}"
        )

    identificacao = casos[
        sorted(COLUNAS_OBRIGATORIAS)
    ]

    if (
        identificacao.isna().any().any()
        or identificacao.apply(
            lambda coluna: coluna.str.strip().eq("")
        ).any().any()
    ):
        raise ValueError(
            "Existem informações obrigatórias ausentes."
        )

    if casos["caso_id"].duplicated().any():
        raise ValueError(
            "Existem identificadores de casos duplicados."
        )

    if casos.duplicated(
        subset=["sample_id", "smell"]
    ).any():
        raise ValueError(
            "Existem pares método-smell duplicados."
        )

    if not casos["rotulo_referencia"].isin(
        ["0", "1"]
    ).all():
        raise ValueError(
            "Existem rótulos de referência inválidos."
        )

    if not casos["smell"].isin(
        SMELLS_INVESTIGADOS
    ).all():
        raise ValueError(
            "Existem code smells fora do escopo."
        )


# ==========================================================
# ESTRATIFICAÇÃO E ORDENAÇÃO ALEATÓRIA
# ==========================================================


def ordenar_candidatos(
    casos: pd.DataFrame,
) -> pd.DataFrame:
    """Gera uma ordem aleatória reproduzível por estrato."""

    gerador = random.Random(SEMENTE_ALEATORIA)

    estratos = []

    quantidade_minima = (
        CASOS_POR_ESTRATO
        + CASOS_PILOTO_POR_ESTRATO
    )

    for smell in SMELLS_INVESTIGADOS:

        for rotulo in ROTULOS_REFERENCIA:

            filtro = (
                casos["smell"].eq(smell)
                & casos["rotulo_referencia"].eq(
                    str(rotulo)
                )
            )

            estrato = (
                casos.loc[filtro]
                .sort_values("caso_id")
                .reset_index(drop=True)
                .copy()
            )

            if len(estrato) < quantidade_minima:
                raise ValueError(
                    f"Candidatos insuficientes no estrato "
                    f"{smell}, rótulo {rotulo}. "
                    f"Disponíveis: {len(estrato)}. "
                    f"Necessários: {quantidade_minima}."
                )

            indices = list(range(len(estrato)))

            gerador.shuffle(indices)

            estrato = (
                estrato.iloc[indices]
                .reset_index(drop=True)
            )

            nome_smell = smell.replace(" ", "_")

            nome_rotulo = (
                "positivo" if rotulo == 1
                else "negativo"
            )

            estrato["estrato"] = (
                f"{nome_smell}_{nome_rotulo}"
            )

            estrato["ordem_sorteio"] = range(
                1,
                len(estrato) + 1,
            )

            estratos.append(estrato)

    return pd.concat(
        estratos,
        ignore_index=True,
    )


# ==========================================================
# RESUMO DA AMOSTRAGEM
# ==========================================================


def exibir_resumo_amostragem(
    candidatos: pd.DataFrame,
) -> None:
    """Apresenta os parâmetros da amostragem."""

    total_estratos = (
        len(SMELLS_INVESTIGADOS)
        * len(ROTULOS_REFERENCIA)
    )

    total_principal = (
        total_estratos * CASOS_POR_ESTRATO
    )

    total_piloto = (
        total_estratos * CASOS_PILOTO_POR_ESTRATO
    )

    print("\n=== AMOSTRAGEM EXPERIMENTAL ===")

    print(f"\nSemente aleatória: {SEMENTE_ALEATORIA}")

    print(f"Total de estratos: {total_estratos}")

    print(
        f"Total de candidatos: {len(candidatos)}"
    )

    print(
        f"Casos principais por estrato: "
        f"{CASOS_POR_ESTRATO}"
    )

    print(
        f"Casos principais planejados: "
        f"{total_principal}"
    )

    print(
        f"Casos piloto planejados: "
        f"{total_piloto}"
    )

    print(
        f"Total de casos planejados: "
        f"{total_principal + total_piloto}"
    )

    print("\nCandidatos disponíveis por estrato:")

    distribuicao = (
        candidatos.groupby("estrato", sort=True)
        .size()
    )

    print(distribuicao.to_string())

    print("\nPrimeiros candidatos de cada estrato:")

    primeiros = candidatos.groupby(
        "estrato",
        sort=False,
    ).head(
        CASOS_POR_ESTRATO
        + CASOS_PILOTO_POR_ESTRATO
    )

    colunas_exibicao = [
        "caso_id",
        "estrato",
        "ordem_sorteio",
    ]

    print(
        primeiros[colunas_exibicao]
        .to_string(index=False)
    )

    print(
        "\nA seleção definitiva depende "
        "da verificação de elegibilidade."
    )


# ==========================================================
# EXPORTAÇÃO
# ==========================================================


def salvar_candidatos(
    candidatos: pd.DataFrame,
) -> None:
    """Exporta os candidatos em ordem de sorteio."""

    DIRETORIO_SAIDA.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_saida = (
        DIRETORIO_SAIDA
        / "candidatos_ordenados.csv"
    )

    candidatos.to_csv(
        caminho_saida,
        index=False,
        encoding="utf-8",
    )

    print(
        f"\nCandidatos salvos em: {caminho_saida}"
    )


def calcular_hash_arquivo(caminho: Path) -> str:
    """Gera uma identificação SHA-256 do arquivo."""

    return hashlib.sha256(
        caminho.read_bytes()
    ).hexdigest()


def salvar_configuracao() -> None:
    """Registra os parâmetros da amostragem."""

    total_estratos = (
        len(SMELLS_INVESTIGADOS)
        * len(ROTULOS_REFERENCIA)
    )

    configuracao = {
        "metodo": (
            "amostragem aleatoria estratificada "
            "sem reposicao"
        ),
        "semente_aleatoria": SEMENTE_ALEATORIA,
        "smells_investigados": SMELLS_INVESTIGADOS,
        "rotulos_referencia": ROTULOS_REFERENCIA,
        "casos_por_estrato": CASOS_POR_ESTRATO,
        "casos_piloto_por_estrato": (
            CASOS_PILOTO_POR_ESTRATO
        ),
        "total_casos_principais": (
            total_estratos * CASOS_POR_ESTRATO
        ),
        "total_casos_piloto": (
            total_estratos * CASOS_PILOTO_POR_ESTRATO
        ),
        "origem": (
            "dados/processados/"
            "casos_consolidados.csv"
        ),
        "hash_sha256_origem": (
            calcular_hash_arquivo(CAMINHO_CASOS)
        ),
        "versao_python": platform.python_version(),
        "versao_pandas": pd.__version__,
        "criterio_selecao": (
            "Selecionar o primeiro candidato elegivel "
            "de cada estrato para o piloto e os "
            "proximos candidatos elegiveis para "
            "o experimento principal."
        ),
        "criterio_substituicao": (
            "Utilizar o proximo candidato elegivel "
            "do mesmo estrato, respeitando a ordem "
            "do sorteio."
        ),
        "criterio_expansao": (
            "Acrescentar os proximos candidatos "
            "elegiveis do mesmo estrato, sem "
            "realizar um novo sorteio."
        ),
        "situacao": (
            "ordenacao de candidatos realizada; "
            "elegibilidade pendente"
        ),
    }

    DIRETORIO_SAIDA.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_saida = (
        DIRETORIO_SAIDA
        / "configuracao_amostragem.json"
    )

    with caminho_saida.open(
        "w",
        encoding="utf-8",
    ) as arquivo:

        json.dump(
            configuracao,
            arquivo,
            ensure_ascii=False,
            indent=4,
        )

    print(
        f"Configuração salva em: {caminho_saida}"
    )


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    # Carregamento dos casos consolidados.
    casos = carregar_casos(CAMINHO_CASOS)

    # Validação dos dados de entrada.
    validar_casos(casos)

    # Geração da ordem aleatória dos candidatos.
    candidatos = ordenar_candidatos(casos)

    # Apresentação dos resultados.
    exibir_resumo_amostragem(candidatos)

    # Exportação dos dados e configurações.
    salvar_candidatos(candidatos)

    salvar_configuracao()


if __name__ == "__main__":
    main()
