from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
import argparse
import hashlib
import re

import pandas as pd


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

CAMINHO_CANDIDATOS = (
    RAIZ_PROJETO
    / "dados"
    / "amostras"
    / "candidatos_ordenados.csv"
)

DIRETORIO_CODIGO = (
    RAIZ_PROJETO / "dados" / "codigo"
)

DIRETORIO_AMOSTRAS = (
    RAIZ_PROJETO / "dados" / "amostras"
)

TEMPO_LIMITE_REQUISICAO = 30

ESTRATOS = [
    "feature_envy_negativo",
    "feature_envy_positivo",
    "long_method_negativo",
    "long_method_positivo",
]

COLUNAS_OBRIGATORIAS = {
    "caso_id",
    "estrato",
    "ordem_sorteio",
    "repository",
    "commit_hash",
    "path",
    "start_line",
    "end_line",
    "code_name",
}


# ==========================================================
# CARREGAMENTO DOS CANDIDATOS
# ==========================================================


def carregar_candidatos() -> pd.DataFrame:
    """Carrega os candidatos em ordem de sorteio."""

    if not CAMINHO_CANDIDATOS.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {CAMINHO_CANDIDATOS}"
        )

    candidatos = pd.read_csv(
        CAMINHO_CANDIDATOS,
        dtype=str,
        encoding="utf-8",
    )

    colunas_ausentes = (
        COLUNAS_OBRIGATORIAS
        - set(candidatos.columns)
    )

    if colunas_ausentes:
        raise ValueError(
            f"Colunas ausentes: {sorted(colunas_ausentes)}"
        )

    candidatos["ordem_sorteio"] = (
        candidatos["ordem_sorteio"].astype(int)
    )

    return candidatos


def obter_lote(
    candidatos: pd.DataFrame,
    inicio: int,
    quantidade: int,
    estrato: str | None = None,
) -> pd.DataFrame:
    """Obtém candidatos respeitando a ordem original."""

    fim = inicio + quantidade - 1

    filtro = candidatos["ordem_sorteio"].between(
        inicio,
        fim,
    )

    if estrato is not None:
        filtro = filtro & candidatos["estrato"].eq(
            estrato
        )

    return (
        candidatos.loc[filtro]
        .sort_values(["estrato", "ordem_sorteio"])
        .reset_index(drop=True)
    )


# ==========================================================
# CONSTRUÇÃO DA URL DO GITHUB
# ==========================================================


def normalizar_repositorio(repositorio: str) -> str:
    """Converte endereços GitHub para proprietário/repositório."""

    repositorio = repositorio.strip()

    if repositorio.startswith("git@github.com:"):

        repositorio = repositorio.removeprefix(
            "git@github.com:"
        )

    else:

        endereco = urlparse(repositorio)

        if endereco.hostname != "github.com":
            raise ValueError(
                f"Repositório não suportado: {repositorio}"
            )

        repositorio = endereco.path

    repositorio = (
        repositorio.strip("/")
        .removesuffix(".git")
    )

    if not re.fullmatch(
        r"[\w.-]+/[\w.-]+",
        repositorio,
    ):
        raise ValueError(
            f"Formato de repositório inválido: {repositorio}"
        )

    return repositorio


def construir_url_codigo(
    repositorio: str,
    commit_hash: str,
    caminho: str,
) -> str:
    """Constrói a URL do arquivo na revisão indicada."""

    repositorio = normalizar_repositorio(
        repositorio
    )

    commit_hash = commit_hash.strip()

    if not re.fullmatch(
        r"[a-fA-F0-9]{40}",
        commit_hash,
    ):
        raise ValueError(
            f"Hash de commit inválido: {commit_hash}"
        )

    caminho = caminho.strip().lstrip("/")

    if not caminho.lower().endswith(".java"):
        raise ValueError(
            f"O arquivo não é Java: {caminho}"
        )

    caminho = quote(caminho, safe="/")

    return (
        "https://raw.githubusercontent.com/"
        f"{repositorio}/{commit_hash}/{caminho}"
    )


# ==========================================================
# RECUPERAÇÃO DO CÓDIGO
# ==========================================================


def baixar_codigo(url: str) -> bytes:
    """Recupera os bytes do arquivo original."""

    requisicao = Request(
        url,
        headers={
            "User-Agent": "Pesquisa-Code-Smells-LLMs"
        },
    )

    with urlopen(
        requisicao,
        timeout=TEMPO_LIMITE_REQUISICAO,
    ) as resposta:

        return resposta.read()


def extrair_metodo(
    codigo: str,
    linha_inicial: int,
    linha_final: int,
) -> str:
    """Extrai o intervalo de linhas indicado pelo MLCQ."""

    linhas = codigo.splitlines(keepends=True)

    if linha_inicial < 1:
        raise ValueError(
            "Linha inicial inválida."
        )

    if linha_final < linha_inicial:
        raise ValueError(
            "Intervalo de linhas inválido."
        )

    if linha_final > len(linhas):
        raise ValueError(
            "Linha final ultrapassa o tamanho do arquivo."
        )

    metodo = "".join(
        linhas[linha_inicial - 1:linha_final]
    )

    if not metodo.strip():
        raise ValueError(
            "O trecho extraído está vazio."
        )

    return metodo


# ==========================================================
# ARMAZENAMENTO DOS CÓDIGOS
# ==========================================================


def salvar_codigo(
    caso_id: str,
    codigo_original: bytes,
    metodo: str,
) -> Path:
    """Armazena o arquivo original e o método isolado."""

    if not re.fullmatch(
        r"[\w.-]+",
        caso_id,
    ) or caso_id in {".", ".."}:
        raise ValueError("Identificador de caso inválido.")

    diretorio_caso = (
        DIRETORIO_CODIGO / caso_id
    )

    diretorio_caso.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_original = (
        diretorio_caso / "arquivo_original.java"
    )

    caminho_metodo = (
        diretorio_caso / "metodo_isolado.java"
    )

    caminho_original.write_bytes(
        codigo_original
    )

    caminho_metodo.write_bytes(
        metodo.encode("utf-8")
    )

    return diretorio_caso


# ==========================================================
# PROCESSAMENTO DOS CASOS
# ==========================================================


def recuperar_caso(caso: pd.Series) -> dict:
    """Recupera o código original de um candidato."""

    caso_id = caso["caso_id"]

    registro = {
        "caso_id": caso_id,
        "estrato": caso["estrato"],
        "ordem_sorteio": caso["ordem_sorteio"],
        "repository": caso["repository"],
        "commit_hash": caso["commit_hash"],
        "path": caso["path"],
        "code_name": caso["code_name"],
        "start_line": caso["start_line"],
        "end_line": caso["end_line"],
        "url_codigo": "",
        "sha256_arquivo_original": "",
        "sha256_metodo_isolado": "",
        "diretorio_codigo": "",
        "status": "",
        "motivo": "",
    }

    try:

        url = construir_url_codigo(
            repositorio=caso["repository"],
            commit_hash=caso["commit_hash"],
            caminho=caso["path"],
        )

        registro["url_codigo"] = url

        codigo_original = baixar_codigo(url)

        codigo = codigo_original.decode(
            "utf-8-sig"
        )

        metodo = extrair_metodo(
            codigo=codigo,
            linha_inicial=int(caso["start_line"]),
            linha_final=int(caso["end_line"]),
        )

        diretorio = salvar_codigo(
            caso_id,
            codigo_original,
            metodo,
        )

        registro["diretorio_codigo"] = (
            diretorio.relative_to(
                RAIZ_PROJETO
            ).as_posix()
        )

        registro["sha256_arquivo_original"] = (
            hashlib.sha256(
                codigo_original
            ).hexdigest()
        )

        registro["sha256_metodo_isolado"] = (
            hashlib.sha256(
                metodo.encode("utf-8")
            ).hexdigest()
        )

        registro["status"] = (
            "recuperado_pendente_validacao"
        )

    except HTTPError as erro:

        registro["status"] = (
            "falha_recuperacao"
        )

        registro["motivo"] = (
            f"HTTP {erro.code}: {erro.reason}"
        )

    except (URLError, TimeoutError) as erro:

        registro["status"] = (
            "falha_conexao"
        )

        registro["motivo"] = str(erro)

    except (ValueError, TypeError) as erro:

        registro["status"] = (
            "falha_extracao"
        )

        registro["motivo"] = str(erro)

    except OSError as erro:

        registro["status"] = (
            "falha_arquivo"
        )

        registro["motivo"] = str(erro)

    return registro


# ==========================================================
# REGISTRO DA RECUPERAÇÃO
# ==========================================================


def salvar_registros(
    registros: list[dict],
) -> None:
    """Preserva o histórico de tentativas de recuperação."""

    DIRETORIO_AMOSTRAS.mkdir(
        parents=True,
        exist_ok=True,
    )

    caminho_saida = (
        DIRETORIO_AMOSTRAS
        / "registro_recuperacao.csv"
    )

    novos_registros = pd.DataFrame(
        registros
    )

    if caminho_saida.is_file():

        anteriores = pd.read_csv(
            caminho_saida,
            dtype=str,
            keep_default_na=False,
        )

        resultado = pd.concat(
            [anteriores, novos_registros],
            ignore_index=True,
        )

    else:

        resultado = novos_registros

    resultado.to_csv(
        caminho_saida,
        index=False,
        encoding="utf-8",
    )

    print(
        f"\nRegistro salvo em: {caminho_saida}"
    )


def exibir_resumo(
    registros: list[dict],
) -> None:
    """Apresenta os resultados do lote processado."""

    resultado = pd.DataFrame(
        registros
    )

    print("\n=== RESUMO DA RECUPERAÇÃO ===")

    print(
        f"\nTotal de candidatos: {len(resultado)}"
    )

    print("\nDistribuição por status:")

    print(
        resultado["status"]
        .value_counts()
        .to_string()
    )

    print("\nDistribuição por estrato e status:")

    print(
        pd.crosstab(
            resultado["estrato"],
            resultado["status"],
        ).to_string()
    )

    falhas = resultado.loc[
        resultado["status"].ne(
            "recuperado_pendente_validacao"
        )
    ]

    if not falhas.empty:

        print("\nFalhas encontradas:")

        print(
            falhas[
                ["caso_id", "status", "motivo"]
            ].to_string(index=False)
        )


# ==========================================================
# ARGUMENTOS DE EXECUÇÃO
# ==========================================================


def obter_argumentos():
    """Permite recuperar lotes adicionais de candidatos."""

    parser = argparse.ArgumentParser(
        description=(
            "Recupera arquivos Java do MLCQ."
        )
    )

    parser.add_argument(
        "--inicio",
        type=int,
        default=1,
    )

    parser.add_argument(
        "--quantidade",
        type=int,
        default=6,
    )

    parser.add_argument(
        "--estrato",
        choices=ESTRATOS,
        default=None,
    )

    argumentos = parser.parse_args()

    if (
        argumentos.inicio < 1
        or argumentos.quantidade < 1
    ):
        parser.error(
            "Início e quantidade devem ser positivos."
        )

    return argumentos


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    argumentos = obter_argumentos()

    candidatos = carregar_candidatos()

    lote = obter_lote(
        candidatos=candidatos,
        inicio=argumentos.inicio,
        quantidade=argumentos.quantidade,
        estrato=argumentos.estrato,
    )

    if lote.empty:

        print("Nenhum candidato encontrado.")

        return

    print("\n=== RECUPERAÇÃO DOS CÓDIGOS JAVA ===")

    print(
        f"\nCandidatos a recuperar: {len(lote)}"
    )

    registros = []

    for indice, caso in lote.iterrows():

        print(
            f"\n[{indice + 1}/{len(lote)}] "
            f"{caso['caso_id']}"
        )

        registro = recuperar_caso(caso)

        registros.append(registro)

        print(
            f"Status: {registro['status']}"
        )

        if registro["motivo"]:

            print(
                f"Motivo: {registro['motivo']}"
            )

    salvar_registros(registros)

    exibir_resumo(registros)


if __name__ == "__main__":
    main()
