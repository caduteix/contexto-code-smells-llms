from pathlib import Path

import pandas as pd

# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

CAMINHO_DATASET = (
    RAIZ_PROJETO / "dados" / "brutos" / "MLCQCodeSmellSamples.csv"
)

DIRETORIO_SAIDA = RAIZ_PROJETO / "dados" / "processados"

SMELLS_INVESTIGADOS = {
    "feature envy",
    "long method",
}

MAPEAMENTO_SEVERIDADES = {
    "none": 0,
    "minor": 1,
    "major": 1,
    "critical": 1,
}

COLUNAS_OBRIGATORIAS = {
    "id",
    "reviewer_id",
    "sample_id",
    "smell",
    "severity",
    "type",
    "code_name",
    "repository",
    "commit_hash",
    "path",
    "start_line",
    "end_line",
    "link",
}

COLUNAS_AGRUPAMENTO = [
    "sample_id",
    "smell",
]

COLUNAS_IDENTIFICACAO = [
    "type",
    "code_name",
    "repository",
    "commit_hash",
    "path",
    "start_line",
    "end_line",
    "link",
]


# ==========================================================
# CARREGAMENTO E VALIDAÇÃO
# ==========================================================


def carregar_dataset(caminho: Path) -> pd.DataFrame:
    """Carrega o dataset original MLCQ."""

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Dataset não encontrado: {caminho}"
        )

    return pd.read_csv(
        caminho,
        sep=None,
        engine="python",
        encoding="utf-8-sig",
        dtype=str,
    )


def validar_estrutura(dataset: pd.DataFrame) -> None:
    """Verifica a existência das colunas obrigatórias."""

    colunas_ausentes = (
        COLUNAS_OBRIGATORIAS - set(dataset.columns)
    )

    if colunas_ausentes:
        raise ValueError(
            f"Colunas obrigatórias ausentes: "
            f"{sorted(colunas_ausentes)}"
        )


# ==========================================================
# INSPEÇÃO DO DATASET
# ==========================================================


def inspecionar_dataset(dataset: pd.DataFrame) -> None:
    """Apresenta informações sobre a estrutura do dataset."""

    print("\n=== INSPEÇÃO DO DATASET MLCQ ===")

    print(f"\nTotal de registros: {len(dataset)}")
    print(f"Total de colunas: {len(dataset.columns)}")

    print("\nColunas disponíveis:")

    for coluna in dataset.columns:
        print(f"  - {coluna}")

    print("\nValores ausentes por coluna:")
    print(dataset.isna().sum().to_string())

    print("\nRegistros completamente duplicados:")
    print(dataset.duplicated().sum())

    colunas_inspecao = {
        "smell": "Distribuição por code smell",
        "severity": "Distribuição por severidade",
        "type": "Tipos de elementos de código",
    }

    for coluna, descricao in colunas_inspecao.items():
        if coluna in dataset.columns:
            print(f"\n{descricao}:")
            print(
                dataset[coluna]
                .value_counts(dropna=False)
                .to_string()
            )

    print("\nDistribuição de severidades por code smell:")

    distribuicao = pd.crosstab(
        dataset["smell"],
        dataset["severity"],
        dropna=False,
    )

    print(distribuicao.to_string())


# ==========================================================
# FILTRAGEM E BINARIZAÇÃO
# ==========================================================


def filtrar_avaliacoes(
    dataset: pd.DataFrame,
) -> pd.DataFrame:
    """Seleciona os smells e tipos de código investigados."""

    smells = dataset["smell"].str.strip().str.lower()
    tipos = dataset["type"].str.strip().str.lower()

    filtro = (
        smells.isin(SMELLS_INVESTIGADOS)
        & tipos.eq("function")
    )

    return dataset.loc[filtro].copy()


def binarizar_severidades(
    avaliacoes: pd.DataFrame,
) -> pd.DataFrame:
    """Converte as severidades em rótulos binários."""

    avaliacoes = avaliacoes.copy()

    severidades = (
        avaliacoes["severity"].str.strip().str.lower()
    )

    avaliacoes["rotulo_binario"] = (
        severidades
        .map(MAPEAMENTO_SEVERIDADES)
        .astype("Int64")
    )

    return avaliacoes


def exibir_resumo_processamento(
    dataset: pd.DataFrame,
    avaliacoes: pd.DataFrame,
) -> None:
    """Exibe as contagens após o processamento."""

    print("\n=== FILTRAGEM E BINARIZAÇÃO ===")

    print(f"\nAvaliações originais: {len(dataset)}")
    print(f"Avaliações filtradas: {len(avaliacoes)}")

    total_removido = len(dataset) - len(avaliacoes)

    print(f"Avaliações fora do escopo: {total_removido}")

    positivos = (
        avaliacoes["rotulo_binario"] == 1
    ).sum()

    negativos = (
        avaliacoes["rotulo_binario"] == 0
    ).sum()

    invalidos = (
        avaliacoes["rotulo_binario"].isna().sum()
    )

    print(f"\nAvaliações positivas: {positivos}")
    print(f"Avaliações negativas: {negativos}")
    print(f"Avaliações inválidas: {invalidos}")

    print("\nDistribuição dos rótulos por code smell:")

    distribuicao = pd.crosstab(
        avaliacoes["smell"],
        avaliacoes["rotulo_binario"],
    )

    distribuicao = distribuicao.reindex(
        columns=[0, 1],
        fill_value=0,
    ).rename(
        columns={
            0: "Negativos",
            1: "Positivos",
        }
    )

    print(distribuicao.to_string())


def salvar_avaliacoes(
    avaliacoes: pd.DataFrame,
) -> None:
    """Exporta as avaliações filtradas e binarizadas."""

    DIRETORIO_SAIDA.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_saida = (
        DIRETORIO_SAIDA / "avaliacoes_filtradas.csv"
    )

    avaliacoes.to_csv(
        caminho_saida,
        index=False,
        encoding="utf-8",
    )

    print(f"\nArquivo salvo em: {caminho_saida}")


# ==========================================================
# CONSOLIDAÇÃO DOS RÓTULOS DE REFERÊNCIA
# ==========================================================


def consolidar_avaliacoes(
    avaliacoes: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Consolida os rótulos humanos por maioria."""

    casos = []
    exclusoes = []

    identificadores = avaliacoes[COLUNAS_AGRUPAMENTO]

    if (
        identificadores.isna().any().any()
        or identificadores.apply(
            lambda coluna: coluna.str.strip().eq("")
        ).any().any()
    ):
        raise ValueError(
            "Existem avaliações sem identificação do caso."
        )

    grupos = avaliacoes.groupby(
        COLUNAS_AGRUPAMENTO,
        sort=True,
    )

    for (sample_id, smell), grupo in grupos:

        votos_positivos = int(
            (grupo["rotulo_binario"] == 1).sum()
        )

        votos_negativos = int(
            (grupo["rotulo_binario"] == 0).sum()
        )

        votos_invalidos = int(
            (~grupo["rotulo_binario"].isin([0, 1])).sum()
        )

        total_avaliacoes = len(grupo)

        registro = {
            "caso_id": (
                f"{sample_id}_{smell.replace(' ', '_')}"
            ),
            "sample_id": sample_id,
            "smell": smell,
            "total_avaliacoes": total_avaliacoes,
            "total_avaliadores": (
                grupo["reviewer_id"].nunique()
            ),
            "votos_positivos": votos_positivos,
            "votos_negativos": votos_negativos,
            "votos_invalidos": votos_invalidos,
        }

        metadados = grupo[COLUNAS_IDENTIFICACAO]

        metadados_inconsistentes = (
            metadados.nunique(dropna=False) > 1
        ).any()

        identificacao_ausente = (
            metadados.isna().any().any()
            or metadados.apply(
                lambda coluna: coluna.str.strip().eq("")
            ).any().any()
        )

        avaliador_ausente = (
            grupo["reviewer_id"].isna().any()
            or grupo["reviewer_id"].str.strip().eq("").any()
        )

        avaliador_repetido = (
            grupo["reviewer_id"].duplicated().any()
        )

        # Exclui casos com metadados inconsistentes.
        if metadados_inconsistentes:
            registro["motivo_exclusao"] = (
                "metadados_inconsistentes"
            )
            exclusoes.append(registro)
            continue

        # Exclui casos sem informações de identificação.
        if identificacao_ausente:
            registro["motivo_exclusao"] = (
                "identificacao_ausente"
            )
            exclusoes.append(registro)
            continue

        # Exclui casos sem identificação dos avaliadores.
        if avaliador_ausente:
            registro["motivo_exclusao"] = (
                "avaliador_ausente"
            )
            exclusoes.append(registro)
            continue

        # Evita contabilizar múltiplos votos
        # do mesmo avaliador.
        if avaliador_repetido:
            registro["motivo_exclusao"] = (
                "avaliador_repetido"
            )
            exclusoes.append(registro)
            continue

        # Exclui casos com severidades inválidas.
        if votos_invalidos > 0:
            registro["motivo_exclusao"] = (
                "severidade_invalida"
            )
            exclusoes.append(registro)
            continue

        # Exclui casos sem maioria definida.
        if votos_positivos == votos_negativos:
            registro["motivo_exclusao"] = (
                "empate_na_votacao"
            )
            exclusoes.append(registro)
            continue

        # Define o rótulo de referência por maioria.
        rotulo_referencia = int(
            votos_positivos > votos_negativos
        )

        # Calcula a proporção de votos da maioria.
        concordancia = (
            max(votos_positivos, votos_negativos)
            / total_avaliacoes
        )

        registro["rotulo_referencia"] = (
            rotulo_referencia
        )

        registro["concordancia_maioria"] = (
            concordancia
        )

        # Preserva os metadados do código original.
        primeira_avaliacao = grupo.iloc[0]

        for coluna in COLUNAS_IDENTIFICACAO:
            registro[coluna] = primeira_avaliacao[coluna]

        casos.append(registro)

    colunas_base = [
        "caso_id",
        "sample_id",
        "smell",
        "total_avaliacoes",
        "total_avaliadores",
        "votos_positivos",
        "votos_negativos",
        "votos_invalidos",
    ]

    casos_consolidados = pd.DataFrame(
        casos,
        columns=(
            colunas_base
            + [
                "rotulo_referencia",
                "concordancia_maioria",
            ]
            + COLUNAS_IDENTIFICACAO
        ),
    )

    casos_excluidos = pd.DataFrame(
        exclusoes,
        columns=(
            colunas_base
            + ["motivo_exclusao"]
        ),
    )

    return casos_consolidados, casos_excluidos


def exibir_resumo_consolidacao(
    casos: pd.DataFrame,
    exclusoes: pd.DataFrame,
) -> None:
    """Apresenta os resultados da consolidação."""

    print("\n=== CONSOLIDAÇÃO DOS RÓTULOS ===")

    total = len(casos) + len(exclusoes)

    print(f"\nTotal de casos identificados: {total}")
    print(f"Casos consolidados: {len(casos)}")
    print(f"Casos excluídos: {len(exclusoes)}")

    positivos = (
        casos["rotulo_referencia"] == 1
    ).sum()

    negativos = (
        casos["rotulo_referencia"] == 0
    ).sum()

    print(f"\nCasos positivos: {positivos}")
    print(f"Casos negativos: {negativos}")

    print("\nDistribuição por code smell:")

    distribuicao = pd.crosstab(
        casos["smell"],
        casos["rotulo_referencia"],
    )

    distribuicao = distribuicao.reindex(
        columns=[0, 1],
        fill_value=0,
    ).rename(
        columns={
            0: "Negativos",
            1: "Positivos",
        }
    )

    print(distribuicao.to_string())

    print("\nQuantidade de avaliações por caso:")

    print(
        casos["total_avaliacoes"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    if not exclusoes.empty:
        print("\nMotivos de exclusão:")

        print(
            exclusoes["motivo_exclusao"]
            .value_counts()
            .to_string()
        )


def salvar_consolidacao(
    casos: pd.DataFrame,
    exclusoes: pd.DataFrame,
) -> None:
    """Exporta os casos consolidados e excluídos."""

    DIRETORIO_SAIDA.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_casos = (
        DIRETORIO_SAIDA / "casos_consolidados.csv"
    )

    caminho_exclusoes = (
        DIRETORIO_SAIDA / "casos_excluidos.csv"
    )

    casos.to_csv(
        caminho_casos,
        index=False,
        encoding="utf-8",
    )

    exclusoes.to_csv(
        caminho_exclusoes,
        index=False,
        encoding="utf-8",
    )

    print(f"\nCasos salvos em: {caminho_casos}")
    print(f"Exclusões salvas em: {caminho_exclusoes}")


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    # Carregamento e validação.
    dataset = carregar_dataset(CAMINHO_DATASET)

    validar_estrutura(dataset)

    # Inspeção do dataset original.
    inspecionar_dataset(dataset)

    # Filtragem e binarização.
    avaliacoes = filtrar_avaliacoes(dataset)

    avaliacoes = binarizar_severidades(avaliacoes)

    exibir_resumo_processamento(
        dataset,
        avaliacoes,
    )

    salvar_avaliacoes(avaliacoes)

    # Consolidação dos rótulos de referência.
    casos, exclusoes = consolidar_avaliacoes(
        avaliacoes
    )

    exibir_resumo_consolidacao(
        casos,
        exclusoes,
    )

    salvar_consolidacao(
        casos,
        exclusoes,
    )


if __name__ == "__main__":
    main()
