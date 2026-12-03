from pathlib import Path

import pandas as pd


RAIZ_PROJETO = Path(__file__).resolve().parent.parent

CAMINHO_DATASET = (
    RAIZ_PROJETO / "dados" / "brutos" / "MLCQCodeSmellSamples.csv"
)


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

    if {"smell", "severity"}.issubset(dataset.columns):
        print("\nDistribuição de severidades por code smell:")

        distribuicao = pd.crosstab(
            dataset["smell"],
            dataset["severity"],
            dropna=False,
        )

        print(distribuicao.to_string())


def main() -> None:
    dataset = carregar_dataset(CAMINHO_DATASET)
    inspecionar_dataset(dataset)


if __name__ == "__main__":
    main()
