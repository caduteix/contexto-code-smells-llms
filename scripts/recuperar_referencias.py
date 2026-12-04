from pathlib import Path
import argparse
import hashlib
import json
import re

from recuperar_codigo import (
    construir_url_codigo,
    baixar_codigo,
)

from extrair_contexto import (
    PARSER,
    TIPOS_CLASSE,
    TIPOS_METODO,
    percorrer_arvore,
    obter_texto,
    obter_nome,
)


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

DIRETORIO_CODIGO = RAIZ_PROJETO / "dados" / "codigo"

TIPOS_CAMPO = {
    "field_declaration",
    "constant_declaration",
}


# ==========================================================
# CARREGAMENTO DOS METADADOS
# ==========================================================


def carregar_metadados(caso_id: str) -> dict:
    """Carrega os metadados do caso experimental."""

    if not re.fullmatch(r"[\w.-]+", caso_id):
        raise ValueError("Identificador de caso inválido.")

    if caso_id in {".", ".."}:
        raise ValueError("Identificador de caso inválido.")

    caminho = (
        DIRETORIO_CODIGO
        / caso_id
        / "metadados_contexto.json"
    )

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Metadados não encontrados: {caminho}"
        )

    with caminho.open("r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


# ==========================================================
# LOCALIZAÇÃO DAS DECLARAÇÕES
# ==========================================================


def localizar_classe(raiz, codigo: bytes, nome: str):
    """Localiza a classe que declara o membro."""

    classes = [
        no
        for no in percorrer_arvore(raiz)
        if no.type in TIPOS_CLASSE
        and obter_nome(no, codigo) == nome
    ]

    if len(classes) != 1:
        raise ValueError(
            f"Esperava uma classe chamada '{nome}', "
            f"mas encontrei {len(classes)}."
        )

    return classes[0]


def localizar_membros(
    classe,
    codigo: bytes,
    nome_membro: str,
) -> list:
    """Localiza declarações diretas de um membro."""

    corpo = classe.child_by_field_name("body")

    if corpo is None:
        raise ValueError(
            "Corpo da classe não encontrado."
        )

    membros = []

    for no in corpo.named_children:

        if no.type in TIPOS_METODO | {"enum_constant"}:

            if obter_nome(no, codigo) == nome_membro:
                membros.append(no)

        elif no.type in TIPOS_CAMPO:

            for declaracao in no.named_children:

                if declaracao.type != "variable_declarator":
                    continue

                if obter_nome(
                    declaracao,
                    codigo,
                ) == nome_membro:

                    membros.append(no)
                    break

    if not membros:
        raise ValueError(
            f"Membro '{nome_membro}' não encontrado "
            "na classe informada."
        )

    return membros


# ==========================================================
# ARMAZENAMENTO DAS REFERÊNCIAS
# ==========================================================


def salvar_referencia(
    caso_id: str,
    metadados: dict,
    caminho_java: str,
    nome_classe: str,
    nome_membro: str,
    url: str,
    codigo_original: bytes,
    declaracao: str,
    linha_inicial: int,
    linha_final: int,
) -> dict:
    """Salva uma declaração e sua origem."""

    diretorio = (
        DIRETORIO_CODIGO
        / caso_id
        / "referencias_externas"
    )

    diretorio.mkdir(
        parents=True,
        exist_ok=True,
    )

    identificador = hashlib.sha256(
        (
            f"{metadados['commit_hash']}|"
            f"{caminho_java}|"
            f"{linha_inicial}|{linha_final}"
        ).encode("utf-8")
    ).hexdigest()[:16]

    nome_base = (
        f"{nome_classe}__{nome_membro}"
        f"__{identificador}"
    )

    nome_base = re.sub(
        r"[^\w.-]",
        "_",
        nome_base,
    )

    caminho_declaracao = (
        diretorio / f"{nome_base}.java"
    )

    codigo_declaracao = declaracao.encode("utf-8")

    caminho_declaracao.write_bytes(
        codigo_declaracao
    )

    registro = {
        "caso_id": caso_id,
        "repository": metadados["repository"],
        "commit_hash": metadados["commit_hash"],
        "path": caminho_java,
        "classe": nome_classe,
        "membro": nome_membro,
        "linha_inicial": linha_inicial,
        "linha_final": linha_final,
        "url": url,
        "sha256_arquivo_original": (
            hashlib.sha256(
                codigo_original
            ).hexdigest()
        ),
        "sha256_declaracao": (
            hashlib.sha256(
                codigo_declaracao
            ).hexdigest()
        ),
        "arquivo_declaracao": (
            caminho_declaracao.name
        ),
        "status": "recuperada_pendente_revisao",
    }

    caminho_registro = (
        diretorio / f"{nome_base}.json"
    )

    caminho_registro.write_text(
        json.dumps(
            registro,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )

    return registro


# ==========================================================
# RECUPERAÇÃO DAS REFERÊNCIAS
# ==========================================================


def recuperar_referencia(
    caso_id: str,
    caminho_java: str,
    nome_classe: str,
    nome_membro: str,
    linha_inicial: int | None,
) -> None:
    """Recupera um membro na revisão original."""

    metadados = carregar_metadados(caso_id)

    url = construir_url_codigo(
        repositorio=metadados["repository"],
        commit_hash=metadados["commit_hash"],
        caminho=caminho_java,
    )

    print(f"\nRecuperando: {url}")

    codigo_original = baixar_codigo(url)

    codigo = codigo_original.decode(
        "utf-8-sig"
    ).encode("utf-8")

    arvore = PARSER.parse(codigo)

    if arvore.root_node.has_error:
        raise ValueError(
            "O arquivo apresenta erros "
            "na análise sintática."
        )

    classe = localizar_classe(
        arvore.root_node,
        codigo,
        nome_classe,
    )

    membros = localizar_membros(
        classe,
        codigo,
        nome_membro,
    )

    # Uma linha específica permite distinguir
    # diferentes sobrecargas de um método.
    if linha_inicial is not None:

        membros = [
            membro
            for membro in membros
            if membro.start_point.row + 1
            == linha_inicial
        ]

    if len(membros) != 1:

        print("\nDeclarações candidatas:")

        for membro in membros:
            print(
                f"Linhas "
                f"{membro.start_point.row + 1}-"
                f"{membro.end_point.row + 1}"
            )

        raise ValueError(
            "Referência ambígua ou inexistente. "
            "Confira a declaração e informe --linha."
        )

    membro = membros[0]

    declaracao = obter_texto(
        membro,
        codigo,
    )

    registro = salvar_referencia(
        caso_id=caso_id,
        metadados=metadados,
        caminho_java=caminho_java,
        nome_classe=nome_classe,
        nome_membro=nome_membro,
        url=url,
        codigo_original=codigo_original,
        declaracao=declaracao,
        linha_inicial=membro.start_point.row + 1,
        linha_final=membro.end_point.row + 1,
    )

    print("\n=== REFERÊNCIA RECUPERADA ===")

    print(f"Caso: {caso_id}")
    print(f"Classe: {nome_classe}")
    print(f"Membro: {nome_membro}")

    print(
        f"Linhas: {registro['linha_inicial']}-"
        f"{registro['linha_final']}"
    )

    print(
        f"Arquivo: {registro['arquivo_declaracao']}"
    )

    print("\nDeclaração recuperada:\n")
    print(declaracao)


# ==========================================================
# ARGUMENTOS DE EXECUÇÃO
# ==========================================================


def obter_argumentos():

    parser = argparse.ArgumentParser(
        description=(
            "Recupera declarações Java externas "
            "na revisão original do caso."
        )
    )

    parser.add_argument(
        "--caso",
        required=True,
    )

    parser.add_argument(
        "--arquivo",
        required=True,
    )

    parser.add_argument(
        "--classe",
        required=True,
    )

    parser.add_argument(
        "--membro",
        required=True,
    )

    parser.add_argument(
        "--linha",
        type=int,
        default=None,
    )

    return parser.parse_args()


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    argumentos = obter_argumentos()

    recuperar_referencia(
        caso_id=argumentos.caso,
        caminho_java=argumentos.arquivo,
        nome_classe=argumentos.classe,
        nome_membro=argumentos.membro,
        linha_inicial=argumentos.linha,
    )


if __name__ == "__main__":
    main()
