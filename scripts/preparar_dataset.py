from pathlib import Path

import pandas as pd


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

    positivos = (avaliacoes["rotulo_binario"] == 1).sum()
    negativos = (avaliacoes["rotulo_binario"] == 0).sum()
    invalidos = avaliacoes["rotulo_binario"].isna().sum()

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


def main() -> None:
    dataset = carregar_dataset(CAMINHO_DATASET)

    validar_estrutura(dataset)

    inspecionar_dataset(dataset)

    avaliacoes = filtrar_avaliacoes(dataset)

    avaliacoes = binarizar_severidades(avaliacoes)

    exibir_resumo_processamento(dataset, avaliacoes)

    salvar_avaliacoes(avaliacoes)


if __name__ == "__main__":
    main()
