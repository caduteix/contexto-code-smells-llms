from pathlib import Path
from datetime import datetime, timezone
import argparse
import json

import pandas as pd

from recuperar_referencias import recuperar_referencia


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

DIRETORIO_AMOSTRAS = RAIZ_PROJETO / "dados" / "amostras"

CAMINHO_CONFIGURACAO = (
    DIRETORIO_AMOSTRAS / "referencias_piloto.json"
)

CAMINHO_REGISTROS = (
    DIRETORIO_AMOSTRAS / "registro_referencias.csv"
)

CAMPOS_OBRIGATORIOS = {
    "caso",
    "arquivo",
    "classe",
    "membro",
}


# ==========================================================
# CARREGAMENTO DAS REFERÊNCIAS
# ==========================================================


def carregar_referencias(
    caminho: Path,
) -> list[dict]:
    """Carrega e valida as referências configuradas."""

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Configuração não encontrada: {caminho}"
        )

    with caminho.open("r", encoding="utf-8") as arquivo:

        configuracao = json.load(arquivo)

    referencias = configuracao.get("referencias")

    if not isinstance(referencias, list):
        raise ValueError(
            "A configuração deve conter uma lista "
            "chamada 'referencias'."
        )

    identificadores = set()

    for indice, referencia in enumerate(
        referencias,
        start=1,
    ):

        if not isinstance(referencia, dict):
            raise ValueError(
                f"Referência {indice} inválida."
            )

        campos_ausentes = (
            CAMPOS_OBRIGATORIOS
            - referencia.keys()
        )

        if campos_ausentes:
            raise ValueError(
                f"Referência {indice} possui "
                f"campos ausentes: {campos_ausentes}"
            )

        for campo in CAMPOS_OBRIGATORIOS:

            if (
                not isinstance(referencia[campo], str)
                or not referencia[campo].strip()
            ):
                raise ValueError(
                    f"Campo '{campo}' inválido "
                    f"na referência {indice}."
                )

        linha = referencia.get("linha")

        if linha is not None:

            if type(linha) is not int or linha < 1:
                raise ValueError(
                    f"Linha inválida na referência {indice}."
                )

        identificador = (
            referencia["caso"],
            referencia["arquivo"],
            referencia["classe"],
            referencia["membro"],
            linha,
        )

        if identificador in identificadores:
            raise ValueError(
                f"Referência duplicada: {identificador}"
            )

        identificadores.add(identificador)

    return referencias


# ==========================================================
# PROCESSAMENTO
# ==========================================================


def processar_referencia(
    referencia: dict,
) -> dict:
    """Executa e registra uma tentativa de recuperação."""

    registro = {
        "caso_id": referencia["caso"],
        "arquivo": referencia["arquivo"],
        "classe": referencia["classe"],
        "membro": referencia["membro"],
        "linha": referencia.get("linha"),
        "data_execucao": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "",
        "motivo": "",
    }

    try:

        recuperar_referencia(
            caso_id=referencia["caso"],
            caminho_java=referencia["arquivo"],
            nome_classe=referencia["classe"],
            nome_membro=referencia["membro"],
            linha_inicial=referencia.get("linha"),
        )

        registro["status"] = (
            "recuperada_pendente_revisao"
        )

    except (ValueError, OSError) as erro:

        registro["status"] = (
            "falha_recuperacao"
        )

        registro["motivo"] = (
            f"{type(erro).__name__}: {erro}"
        )

        print(
            f"\nFalha: {registro['motivo']}"
        )

    return registro


# ==========================================================
# ARMAZENAMENTO DOS REGISTROS
# ==========================================================


def salvar_registro(
    registro: dict,
) -> None:
    """Acrescenta uma tentativa ao histórico."""

    DIRETORIO_AMOSTRAS.mkdir(
        parents=True,
        exist_ok=True,
    )

    resultado = pd.DataFrame([registro])

    arquivo_existe = (
        CAMINHO_REGISTROS.is_file()
        and CAMINHO_REGISTROS.stat().st_size > 0
    )

    resultado.to_csv(
        CAMINHO_REGISTROS,
        mode="a",
        header=not arquivo_existe,
        index=False,
        encoding="utf-8",
    )


# ==========================================================
# RESUMO
# ==========================================================


def exibir_resumo(
    registros: list[dict],
) -> None:
    """Apresenta os resultados da execução atual."""

    resultado = pd.DataFrame(registros)

    print("\n=== RESUMO DAS REFERÊNCIAS ===")

    print(
        f"\nTotal processado: {len(resultado)}"
    )

    print("\nDistribuição por status:")

    print(
        resultado["status"]
        .value_counts()
        .to_string()
    )

    print("\nReferências processadas:")

    print(
        resultado[
            [
                "classe",
                "membro",
                "status",
            ]
        ].to_string(index=False)
    )

    falhas = resultado.loc[
        resultado["status"].eq(
            "falha_recuperacao"
        )
    ]

    if not falhas.empty:

        print("\nReferências pendentes:")

        print(
            falhas[
                [
                    "classe",
                    "membro",
                    "motivo",
                ]
            ].to_string(index=False)
        )

    print(
        f"\nHistórico salvo em: {CAMINHO_REGISTROS}"
    )


# ==========================================================
# ARGUMENTOS
# ==========================================================


def obter_argumentos():

    parser = argparse.ArgumentParser(
        description=(
            "Recupera referências Java externas em lote."
        )
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=CAMINHO_CONFIGURACAO,
        help="Arquivo JSON de configuração.",
    )

    parser.add_argument(
        "--caso",
        default=None,
        help="Processa somente o caso informado.",
    )

    return parser.parse_args()


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    argumentos = obter_argumentos()

    referencias = carregar_referencias(
        argumentos.config
    )

    if argumentos.caso:

        referencias = [
            referencia
            for referencia in referencias
            if referencia["caso"] == argumentos.caso
        ]

    if not referencias:

        print(
            "Nenhuma referência encontrada "
            "para processamento."
        )

        return

    print("\n=== RECUPERAÇÃO DE REFERÊNCIAS EM LOTE ===")

    print(
        f"\nReferências configuradas: {len(referencias)}"
    )

    registros = []

    for indice, referencia in enumerate(
        referencias,
        start=1,
    ):

        print(
            f"\n[{indice}/{len(referencias)}] "
            f"{referencia['classe']}."
            f"{referencia['membro']}"
        )

        registro = processar_referencia(
            referencia
        )

        registros.append(registro)

        salvar_registro(registro)

    exibir_resumo(registros)


if __name__ == "__main__":
    main()
