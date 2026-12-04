from pathlib import Path
import hashlib
import json

import pandas as pd
import tree_sitter_java
from tree_sitter import Language, Parser


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

DIRETORIO_CODIGO = RAIZ_PROJETO / "dados" / "codigo"

DIRETORIO_AMOSTRAS = RAIZ_PROJETO / "dados" / "amostras"

CAMINHO_REGISTROS = (
    DIRETORIO_AMOSTRAS / "registro_recuperacao.csv"
)

LINGUAGEM_JAVA = Language(tree_sitter_java.language())

PARSER = Parser(LINGUAGEM_JAVA)

TIPOS_METODO = {
    "method_declaration",
    "constructor_declaration",
    "compact_constructor_declaration",
}

TIPOS_CLASSE = {
    "class_declaration",
    "interface_declaration",
    "enum_declaration",
    "record_declaration",
    "annotation_type_declaration",
}


# ==========================================================
# CARREGAMENTO DOS CASOS
# ==========================================================


def carregar_casos_recuperados() -> pd.DataFrame:
    """Carrega os casos recuperados com sucesso."""

    if not CAMINHO_REGISTROS.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {CAMINHO_REGISTROS}"
        )

    registros = pd.read_csv(
        CAMINHO_REGISTROS,
        dtype=str,
        keep_default_na=False,
    )

    recuperados = registros.loc[
        registros["status"].eq(
            "recuperado_pendente_validacao"
        )
    ].copy()

    recuperados = recuperados.drop_duplicates(
        subset=["caso_id"],
        keep="last",
    )

    recuperados["ordem_sorteio"] = (
        recuperados["ordem_sorteio"].astype(int)
    )

    return recuperados.sort_values(
        ["estrato", "ordem_sorteio"]
    ).reset_index(drop=True)


# ==========================================================
# ANÁLISE SINTÁTICA
# ==========================================================


def percorrer_arvore(no):
    """Percorre todos os nós da árvore sintática."""

    pilha = [no]

    while pilha:

        atual = pilha.pop()

        yield atual

        pilha.extend(
            reversed(atual.children)
        )


def obter_texto(no, codigo: bytes) -> str:
    """Extrai o código correspondente a um nó."""

    return codigo[
        no.start_byte:no.end_byte
    ].decode("utf-8")


def obter_nome(no, codigo: bytes) -> str:
    """Obtém o nome de uma declaração."""

    nome = no.child_by_field_name("name")

    if nome is None:
        return ""

    return obter_texto(nome, codigo)


def localizar_metodo(
    raiz,
    linha_inicial: int,
    linha_final: int,
):
    """Localiza o método correspondente às linhas do MLCQ."""

    candidatos = []

    for no in percorrer_arvore(raiz):

        if no.type not in TIPOS_METODO:
            continue

        inicio = no.start_point.row + 1
        fim = no.end_point.row + 1

        if (
            linha_inicial <= inicio
            and fim <= linha_final
        ):
            candidatos.append(no)

    # Prioriza correspondências exatas.
    correspondencias_exatas = [
        no for no in candidatos
        if no.start_point.row + 1 == linha_inicial
        and no.end_point.row + 1 == linha_final
    ]

    if len(correspondencias_exatas) == 1:
        return correspondencias_exatas[0]

    if len(correspondencias_exatas) > 1:
        raise ValueError(
            "Mais de um método corresponde ao intervalo."
        )

    # Remove declarações internas contidas
    # em outros métodos candidatos.
    candidatos = [
        no for no in candidatos
        if not any(
            outro.start_byte <= no.start_byte
            and no.end_byte <= outro.end_byte
            and outro != no
            for outro in candidatos
        )
    ]

    if len(candidatos) != 1:
        raise ValueError(
            f"Não foi possível identificar um único "
            f"método. Candidatos: {len(candidatos)}."
        )

    return candidatos[0]


def localizar_classe_proprietaria(metodo):
    """Localiza a classe mais próxima que contém o método."""

    atual = metodo.parent

    while atual is not None:

        if atual.type in TIPOS_CLASSE:
            return atual

        if atual.type == "object_creation_expression":
            raise ValueError(
                "Método em classe anônima: "
                "necessária validação específica."
            )

        atual = atual.parent

    raise ValueError(
        "Classe proprietária não encontrada."
    )


# ==========================================================
# IDENTIFICAÇÃO PRELIMINAR DE REFERÊNCIAS
# ==========================================================


def identificar_importacoes(
    raiz,
    codigo: bytes,
) -> list[str]:
    """Identifica as importações do arquivo Java."""

    importacoes = []

    for no in raiz.children:

        if no.type == "import_declaration":

            importacoes.append(
                obter_texto(no, codigo)
            )

    return importacoes


def identificar_chamadas(
    metodo,
    codigo: bytes,
) -> list[dict]:
    """Identifica chamadas de métodos no trecho avaliado."""

    chamadas = []

    for no in percorrer_arvore(metodo):

        if no.type != "method_invocation":
            continue

        nome = no.child_by_field_name("name")

        objeto = no.child_by_field_name("object")

        chamadas.append({
            "metodo": (
                obter_texto(nome, codigo)
                if nome is not None
                else ""
            ),
            "objeto": (
                obter_texto(objeto, codigo)
                if objeto is not None
                else ""
            ),
            "expressao": obter_texto(no, codigo),
            "linha": no.start_point.row + 1,
        })

    return chamadas


def identificar_acessos_campos(
    metodo,
    codigo: bytes,
) -> list[dict]:
    """Identifica acessos explícitos a campos."""

    acessos = []

    for no in percorrer_arvore(metodo):

        if no.type != "field_access":
            continue

        acessos.append({
            "expressao": obter_texto(no, codigo),
            "linha": no.start_point.row + 1,
        })

    return acessos


def identificar_criacoes_objetos(
    metodo,
    codigo: bytes,
) -> list[dict]:
    """Identifica instanciações realizadas no método."""

    objetos = []

    for no in percorrer_arvore(metodo):

        if no.type != "object_creation_expression":
            continue

        tipo = no.child_by_field_name("type")

        objetos.append({
            "tipo": (
                obter_texto(tipo, codigo)
                if tipo is not None
                else ""
            ),
            "expressao": obter_texto(no, codigo),
            "linha": no.start_point.row + 1,
        })

    return objetos


# ==========================================================
# PROCESSAMENTO DO CONTEXTO
# ==========================================================


def extrair_contexto_caso(
    caso: pd.Series,
) -> dict:
    """Extrai a classe e identifica referências do método."""

    caso_id = caso["caso_id"]

    diretorio = DIRETORIO_CODIGO / caso_id

    caminho_original = (
        diretorio / "arquivo_original.java"
    )

    caminho_metodo = (
        diretorio / "metodo_isolado.java"
    )

    registro = {
        "caso_id": caso_id,
        "estrato": caso["estrato"],
        "ordem_sorteio": caso["ordem_sorteio"],
        "metodo": "",
        "classe": "",
        "linha_inicial_classe": "",
        "linha_final_classe": "",
        "total_chamadas": 0,
        "total_acessos_campos": 0,
        "total_criacoes_objetos": 0,
        "status": "",
        "motivo": "",
    }

    try:

        original = caminho_original.read_bytes()

        metodo_isolado = caminho_metodo.read_bytes()

        # Validação da integridade dos arquivos.
        hash_original = hashlib.sha256(
            original
        ).hexdigest()

        hash_metodo = hashlib.sha256(
            metodo_isolado
        ).hexdigest()

        if (
            hash_original
            != caso["sha256_arquivo_original"]
        ):
            raise ValueError(
                "Hash do arquivo original divergente."
            )

        if (
            hash_metodo
            != caso["sha256_metodo_isolado"]
        ):
            raise ValueError(
                "Hash do método isolado divergente."
            )

        # Utiliza a mesma decodificação da recuperação.
        codigo = original.decode(
            "utf-8-sig"
        ).encode("utf-8")

        # Constrói a árvore sintática.
        arvore = PARSER.parse(codigo)

        raiz = arvore.root_node

        if raiz.has_error:
            raise ValueError(
                "O arquivo apresenta erros sintáticos "
                "na análise do Tree-sitter."
            )

        # Localiza o método indicado pelo MLCQ.
        metodo = localizar_metodo(
            raiz=raiz,
            linha_inicial=int(caso["start_line"]),
            linha_final=int(caso["end_line"]),
        )

        # Localiza a classe proprietária.
        classe = localizar_classe_proprietaria(metodo)

        nome_metodo = obter_nome(
            metodo,
            codigo,
        )

        nome_classe = obter_nome(
            classe,
            codigo,
        )

        codigo_metodo = obter_texto(
            metodo,
            codigo,
        )

        codigo_classe = obter_texto(
            classe,
            codigo,
        )

        # Verifica a correspondência do método.
        if codigo_metodo not in metodo_isolado.decode(
            "utf-8"
        ):
            raise ValueError(
                "Método sintático não corresponde "
                "ao trecho isolado."
            )

        # Confirma que o trecho original está
        # integralmente presente na classe.
        if metodo_isolado.decode(
            "utf-8"
        ).strip() not in codigo_classe:
            raise ValueError(
                "O trecho original do MLCQ não está "
                "integralmente presente na classe."
            )

        # Identifica importações e referências.
        importacoes = identificar_importacoes(
            raiz,
            codigo,
        )

        chamadas = identificar_chamadas(
            metodo,
            codigo,
        )

        acessos_campos = identificar_acessos_campos(
            metodo,
            codigo,
        )

        criacoes_objetos = identificar_criacoes_objetos(
            metodo,
            codigo,
        )

        # Salva a classe proprietária.
        caminho_classe = (
            diretorio / "classe_proprietaria.java"
        )

        caminho_classe.write_bytes(
            codigo_classe.encode("utf-8")
        )

        # Registra os metadados do contexto.
        metadados = {
            "caso_id": caso_id,
            "repository": caso["repository"],
            "commit_hash": caso["commit_hash"],
            "path": caso["path"],
            "code_name_mlcq": caso["code_name"],
            "metodo": {
                "nome": nome_metodo,
                "linha_inicial": (
                    metodo.start_point.row + 1
                ),
                "linha_final": (
                    metodo.end_point.row + 1
                ),
            },
            "classe": {
                "nome": nome_classe,
                "tipo": classe.type,
                "linha_inicial": (
                    classe.start_point.row + 1
                ),
                "linha_final": (
                    classe.end_point.row + 1
                ),
                "sha256": hashlib.sha256(
                    codigo_classe.encode("utf-8")
                ).hexdigest(),
            },
            "importacoes": importacoes,
            "chamadas_metodos": chamadas,
            "acessos_campos": acessos_campos,
            "criacoes_objetos": criacoes_objetos,
            "referencias_externas": {
                "status": "pendente_resolucao",
                "definicoes_recuperadas": [],
            },
            "status": (
                "classe_extraida_pendente_revisao"
            ),
        }

        caminho_metadados = (
            diretorio / "metadados_contexto.json"
        )

        with caminho_metadados.open(
            "w",
            encoding="utf-8",
        ) as arquivo:

            json.dump(
                metadados,
                arquivo,
                ensure_ascii=False,
                indent=4,
            )

        # Atualiza o registro de processamento.
        registro["metodo"] = nome_metodo

        registro["classe"] = nome_classe

        registro["linha_inicial_classe"] = (
            classe.start_point.row + 1
        )

        registro["linha_final_classe"] = (
            classe.end_point.row + 1
        )

        registro["total_chamadas"] = len(chamadas)

        registro["total_acessos_campos"] = len(
            acessos_campos
        )

        registro["total_criacoes_objetos"] = len(
            criacoes_objetos
        )

        registro["status"] = (
            "classe_extraida_pendente_revisao"
        )

    except (ValueError, OSError) as erro:

        registro["status"] = (
            "falha_extracao_contexto"
        )

        registro["motivo"] = str(erro)

    return registro


# ==========================================================
# EXPORTAÇÃO E RESUMO
# ==========================================================


def salvar_registros(
    registros: list[dict],
) -> None:
    """Exporta os resultados da extração estrutural."""

    caminho_saida = (
        DIRETORIO_AMOSTRAS
        / "registro_extracao_contexto.csv"
    )

    resultado = pd.DataFrame(registros)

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
    """Apresenta o resumo da extração."""

    resultado = pd.DataFrame(registros)

    print("\n=== RESUMO DA EXTRAÇÃO ===")

    print(f"\nTotal de casos: {len(resultado)}")

    print("\nDistribuição por status:")

    print(
        resultado["status"]
        .value_counts()
        .to_string()
    )

    print("\nClasses e métodos identificados:")

    print(
        resultado[
            [
                "caso_id",
                "classe",
                "metodo",
                "total_chamadas",
                "total_acessos_campos",
                "total_criacoes_objetos",
            ]
        ].to_string(index=False)
    )

    falhas = resultado.loc[
        resultado["status"].eq(
            "falha_extracao_contexto"
        )
    ]

    if not falhas.empty:

        print("\nFalhas encontradas:")

        print(
            falhas[
                ["caso_id", "motivo"]
            ].to_string(index=False)
        )


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    casos = carregar_casos_recuperados()

    if casos.empty:

        print(
            "Nenhum caso recuperado encontrado."
        )

        return

    print("\n=== EXTRAÇÃO DO CONTEXTO JAVA ===")

    print(f"\nCasos a processar: {len(casos)}")

    registros = []

    for indice, caso in casos.iterrows():

        print(
            f"\n[{indice + 1}/{len(casos)}] "
            f"{caso['caso_id']}"
        )

        registro = extrair_contexto_caso(caso)

        registros.append(registro)

        print(f"Classe: {registro['classe']}")

        print(f"Método: {registro['metodo']}")

        print(f"Status: {registro['status']}")

        if registro["motivo"]:

            print(
                f"Motivo: {registro['motivo']}"
            )

    salvar_registros(registros)

    exibir_resumo(registros)


if __name__ == "__main__":
    main()
