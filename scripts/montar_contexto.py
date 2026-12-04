from pathlib import Path
import hashlib
import json

import pandas as pd


# ==========================================================
# CONFIGURAÇÕES
# ==========================================================

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

DIRETORIO_CODIGO = RAIZ_PROJETO / "dados" / "codigo"

DIRETORIO_AMOSTRAS = RAIZ_PROJETO / "dados" / "amostras"

CAMINHO_CONFIGURACAO = (
    DIRETORIO_AMOSTRAS / "referencias_piloto.json"
)

CAMINHO_RECUPERACAO = (
    DIRETORIO_AMOSTRAS / "registro_recuperacao.csv"
)

CAMINHO_SAIDA = (
    DIRETORIO_AMOSTRAS / "registro_montagem_contexto.csv"
)


# ==========================================================
# FUNÇÕES AUXILIARES
# ==========================================================


def carregar_json(caminho: Path) -> dict:
    """Carrega um arquivo JSON."""

    return json.loads(
        caminho.read_text(encoding="utf-8")
    )


def calcular_hash(conteudo: bytes) -> str:
    """Calcula o hash SHA-256 de um conteúdo."""

    return hashlib.sha256(conteudo).hexdigest()


def validar_hash(
    conteudo: bytes,
    hash_esperado: str,
    nome: str,
) -> None:
    """Verifica a integridade de um conteúdo."""

    if calcular_hash(conteudo) != hash_esperado:
        raise ValueError(
            f"Hash divergente: {nome}"
        )


def carregar_configuracao() -> list[dict]:
    """Carrega as referências configuradas."""

    configuracao = carregar_json(
        CAMINHO_CONFIGURACAO
    )

    return configuracao["referencias"]


def carregar_recuperacoes() -> dict:
    """Carrega os registros dos métodos recuperados."""

    registros = pd.read_csv(
        CAMINHO_RECUPERACAO,
        dtype=str,
        keep_default_na=False,
    )

    registros = registros.loc[
        registros["status"].eq(
            "recuperado_pendente_validacao"
        )
    ]

    registros = registros.drop_duplicates(
        subset=["caso_id"],
        keep="last",
    )

    return registros.set_index(
        "caso_id"
    ).to_dict(orient="index")


# ==========================================================
# CARREGAMENTO DAS REFERÊNCIAS
# ==========================================================


def carregar_referencias(
    diretorio: Path,
    metadados: dict,
    configuracao: list[dict],
) -> list[dict]:
    """Carrega e valida as declarações externas."""

    pasta = diretorio / "referencias_externas"

    esperadas = [
        referencia
        for referencia in configuracao
        if referencia["caso"] == metadados["caso_id"]
    ]

    disponiveis = []

    if pasta.is_dir():

        for caminho in sorted(pasta.glob("*.json")):

            registro = carregar_json(caminho)

            # Verifica se a referência pertence ao caso.
            if (
                registro["caso_id"]
                != metadados["caso_id"]
            ):
                raise ValueError(
                    "Referência vinculada a outro caso."
                )

            # Verifica a revisão original.
            if (
                registro["commit_hash"]
                != metadados["commit_hash"]
            ):
                raise ValueError(
                    "Referência de revisão diferente."
                )

            # Verifica o repositório de origem.
            if (
                registro["repository"]
                != metadados["repository"]
            ):
                raise ValueError(
                    "Referência de outro repositório."
                )

            nome_arquivo = registro["arquivo_declaracao"]

            if Path(nome_arquivo).name != nome_arquivo:
                raise ValueError(
                    "Nome de declaração inválido."
                )

            caminho_codigo = pasta / nome_arquivo

            codigo = caminho_codigo.read_bytes()

            # Verifica a integridade da declaração.
            validar_hash(
                codigo,
                registro["sha256_declaracao"],
                caminho_codigo.name,
            )

            disponiveis.append({
                **registro,
                "codigo": codigo.decode("utf-8"),
            })

    selecionadas = []

    # Confere se todas as referências configuradas
    # foram efetivamente recuperadas.
    for esperada in esperadas:

        candidatas = [
            referencia
            for referencia in disponiveis
            if referencia["path"] == esperada["arquivo"]
            and referencia["classe"] == esperada["classe"]
            and referencia["membro"] == esperada["membro"]
            and (
                esperada.get("linha") is None
                or referencia["linha_inicial"]
                == esperada["linha"]
            )
        ]

        if len(candidatas) != 1:

            raise ValueError(
                "Referência ausente ou ambígua: "
                f"{esperada['classe']}."
                f"{esperada['membro']}"
            )

        selecionadas.append(candidatas[0])

    # Evita repetir a mesma declaração.
    unicas = {}

    for referencia in selecionadas:

        chave = (
            referencia["path"],
            referencia["linha_inicial"],
            referencia["linha_final"],
        )

        unicas[chave] = referencia

    # Mantém uma ordenação determinística.
    return sorted(
        unicas.values(),
        key=lambda referencia: (
            referencia["path"],
            referencia["linha_inicial"],
            referencia["linha_final"],
        ),
    )


# ==========================================================
# CONSTRUÇÃO DAS CONDIÇÕES EXPERIMENTAIS
# ==========================================================


def construir_condicao_a(
    metodo: str,
) -> str:
    """
    Constrói a condição A.

    Apresenta exclusivamente o método investigado,
    sem informações adicionais de contexto.
    """

    return metodo


def construir_condicao_b(
    metodo: str,
    classe: str,
    referencias: list[dict],
) -> str:
    """
    Constrói a condição B.

    Apresenta a classe proprietária completa,
    contendo o método investigado, e as declarações
    externas diretamente referenciadas.

    O método não é apresentado separadamente,
    evitando sua duplicação na entrada experimental.
    """

    if metodo.strip() not in classe:
        raise ValueError(
            "Método investigado ausente na classe."
        )

    partes = [
        "=== CLASSE PROPRIETARIA ===",
        classe,
    ]

    if referencias:

        partes.append(
            "=== DEFINICOES EXTERNAS ==="
        )

        for referencia in referencias:

            partes.append(
                f"Classe: {referencia['classe']}\n"
                f"Membro: {referencia['membro']}"
            )

            partes.append(
                referencia["codigo"]
            )

    return "\n\n".join(partes)


# ==========================================================
# PROCESSAMENTO DOS CASOS
# ==========================================================


def montar_caso(
    diretorio: Path,
    configuracao: list[dict],
    recuperacoes: dict,
) -> dict:
    """Constrói as condições de um caso experimental."""

    caso_id = diretorio.name

    registro = {
        "caso_id": caso_id,
        "total_referencias": 0,
        "linhas_condicao_a": 0,
        "linhas_condicao_b": 0,
        "caracteres_condicao_a": 0,
        "caracteres_condicao_b": 0,
        "sha256_condicao_a": "",
        "sha256_condicao_b": "",
        "status": "",
        "motivo": "",
    }

    try:

        # Carrega os metadados do caso.
        metadados = carregar_json(
            diretorio / "metadados_contexto.json"
        )

        recuperacao = recuperacoes[caso_id]

        # Carrega o método e a classe proprietária.
        metodo_bytes = (
            diretorio / "metodo_isolado.java"
        ).read_bytes()

        classe_bytes = (
            diretorio / "classe_proprietaria.java"
        ).read_bytes()

        # Valida a integridade do método.
        validar_hash(
            metodo_bytes,
            recuperacao["sha256_metodo_isolado"],
            "metodo_isolado.java",
        )

        # Valida a integridade da classe.
        validar_hash(
            classe_bytes,
            metadados["classe"]["sha256"],
            "classe_proprietaria.java",
        )

        metodo = metodo_bytes.decode("utf-8")

        classe = classe_bytes.decode("utf-8")

        # Confirma que o método original está
        # integralmente presente na classe.
        if metodo.strip() not in classe:
            raise ValueError(
                "Método não encontrado integralmente "
                "na classe proprietária."
            )

        # Carrega as referências externas.
        referencias = carregar_referencias(
            diretorio,
            metadados,
            configuracao,
        )

        # Constrói a condição A.
        condicao_a = construir_condicao_a(
            metodo
        )

        # Constrói a condição B.
        condicao_b = construir_condicao_b(
            metodo,
            classe,
            referencias,
        )

        # Preserva a codificação e evita alterações
        # automáticas nas quebras de linha.
        bytes_a = condicao_a.encode("utf-8")
        bytes_b = condicao_b.encode("utf-8")

        # Salva as condições experimentais.
        (diretorio / "condicao_a.txt").write_bytes(
            bytes_a
        )

        (diretorio / "condicao_b.txt").write_bytes(
            bytes_b
        )

        # Registra informações das entradas.
        registro.update({
            "total_referencias": len(referencias),
            "linhas_condicao_a": len(
                condicao_a.splitlines()
            ),
            "linhas_condicao_b": len(
                condicao_b.splitlines()
            ),
            "caracteres_condicao_a": len(condicao_a),
            "caracteres_condicao_b": len(condicao_b),
            "sha256_condicao_a": calcular_hash(bytes_a),
            "sha256_condicao_b": calcular_hash(bytes_b),
            "status": "montado_pendente_validacao",
        })

        # Registro auxiliar para revisão humana.
        caminho_revisao = (
            diretorio / "revisao_referencias.json"
        )

        # Preserva revisões humanas já existentes.
        if not caminho_revisao.exists():

            revisao = {
                "caso_id": caso_id,
                "status": "pendente_revisao_humana",
                "referencias_recuperadas": [
                    {
                        "classe": ref["classe"],
                        "membro": ref["membro"],
                        "path": ref["path"],
                        "linha_inicial": ref["linha_inicial"],
                        "linha_final": ref["linha_final"],
                        "arquivo": ref["arquivo_declaracao"],
                    }
                    for ref in referencias
                ],
                "referencias_nao_recuperadas": [],
                "referencias_ja_disponiveis": [],
                "observacoes": [],
            }

            caminho_revisao.write_text(
                json.dumps(
                    revisao,
                    ensure_ascii=False,
                    indent=4,
                ),
                encoding="utf-8",
            )

    except (ValueError, OSError, KeyError) as erro:

        registro["status"] = "falha_montagem"

        registro["motivo"] = str(erro)

    return registro


# ==========================================================
# EXPORTAÇÃO E RESUMO
# ==========================================================


def salvar_registros(
    registros: list[dict],
) -> None:
    """Salva os registros da montagem dos contextos."""

    resultado = pd.DataFrame(registros)

    resultado.to_csv(
        CAMINHO_SAIDA,
        index=False,
        encoding="utf-8",
    )


def exibir_resumo(
    registros: list[dict],
) -> None:
    """Apresenta o resumo da montagem experimental."""

    resultado = pd.DataFrame(registros)

    print("\n=== RESUMO DA MONTAGEM ===")

    print(f"\nTotal de casos: {len(resultado)}")

    print("\nDistribuição por status:")

    print(
        resultado["status"]
        .value_counts()
        .to_string()
    )

    print("\nCondições experimentais:")

    print(
        resultado[
            [
                "caso_id",
                "total_referencias",
                "linhas_condicao_a",
                "linhas_condicao_b",
                "caracteres_condicao_a",
                "caracteres_condicao_b",
                "status",
            ]
        ].to_string(index=False)
    )

    falhas = resultado.loc[
        resultado["status"].eq(
            "falha_montagem"
        )
    ]

    if not falhas.empty:

        print("\nFalhas encontradas:")

        print(
            falhas[
                ["caso_id", "motivo"]
            ].to_string(index=False)
        )

    print(
        f"\nRegistro salvo em: {CAMINHO_SAIDA}"
    )


# ==========================================================
# EXECUÇÃO PRINCIPAL
# ==========================================================


def main() -> None:

    configuracao = carregar_configuracao()

    recuperacoes = carregar_recuperacoes()

    diretorios = sorted([
        diretorio
        for diretorio in DIRETORIO_CODIGO.iterdir()
        if diretorio.is_dir()
        and (
            diretorio / "metadados_contexto.json"
        ).is_file()
    ])

    if not diretorios:

        print("Nenhum caso encontrado.")

        return

    print("\n=== MONTAGEM DO CONTEXTO EXPERIMENTAL ===")

    print(f"\nCasos encontrados: {len(diretorios)}")

    registros = []

    for indice, diretorio in enumerate(
        diretorios,
        start=1,
    ):

        print(
            f"\n[{indice}/{len(diretorios)}] "
            f"{diretorio.name}"
        )

        registro = montar_caso(
            diretorio,
            configuracao,
            recuperacoes,
        )

        registros.append(registro)

        print(
            f"Referências: "
            f"{registro['total_referencias']}"
        )

        print(
            f"Linhas condição A: "
            f"{registro['linhas_condicao_a']}"
        )

        print(
            f"Linhas condição B: "
            f"{registro['linhas_condicao_b']}"
        )

        print(f"Status: {registro['status']}")

        if registro["motivo"]:

            print(
                f"Motivo: {registro['motivo']}"
            )

    salvar_registros(registros)

    exibir_resumo(registros)


if __name__ == "__main__":
    main()
