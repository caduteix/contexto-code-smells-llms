import csv
import hashlib
import json
from pathlib import Path
from string import Template


RAIZ = Path(__file__).resolve().parents[1]

DIRETORIO_CODIGO = RAIZ / "dados" / "codigo"

DIRETORIO_PROMPTS = RAIZ / "prompts" / "piloto"

ARQUIVO_TEMPLATE = (
    RAIZ / "prompts" / "templates"
    / "deteccao_code_smell.txt"
)

ARQUIVO_REGISTRO = (
    RAIZ / "dados" / "amostras"
    / "registro_prompts_piloto.csv"
)

ARQUIVO_PLANO = (
    RAIZ / "dados" / "amostras"
    / "plano_consultas_piloto.csv"
)

CASOS_PILOTO = [
    {
        "id": "8673459_feature_envy",
        "identificador": "P01",
        "smell": "feature_envy",
        "assinatura": "onRemove()",
    },
    {
        "id": "9023034_feature_envy",
        "identificador": "P02",
        "smell": "feature_envy",
        "assinatura": (
            "getAndPrepShardHandler("
            "SolrQueryRequest req, ResponseBuilder rb)"
        ),
    },
    {
        "id": "5444150_long_method",
        "identificador": "P03",
        "smell": "long_method",
        "assinatura": "setLocale(Locale locale)",
    },
    {
        "id": "6624215_long_method",
        "identificador": "P04",
        "smell": "long_method",
        "assinatura": "start(Stage stage)",
    },
]

DEFINICOES = {
    "feature_envy": {
        "nome": "Feature Envy",
        "definicao": (
            "Um método apresenta interesse excessivo "
            "em dados ou funcionalidades de outra classe, "
            "em relação aos da sua própria classe, "
            "indicando possível inadequação na "
            "distribuição de responsabilidades."
        ),
    },
    "long_method": {
        "nome": "Long Method",
        "definicao": (
            "Um método possui tamanho excessivo "
            "em relação à sua responsabilidade, "
            "dificultando sua compreensão e manutenção."
        ),
    },
}


def calcular_hash(conteudo):
    return hashlib.sha256(
        conteudo.encode("utf-8")
    ).hexdigest()


def carregar_texto(caminho):
    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {caminho}"
        )

    conteudo = caminho.read_bytes().decode("utf-8-sig")

    if not conteudo.strip():
        raise ValueError(
            f"Arquivo vazio: {caminho}"
        )

    return conteudo


def salvar_texto(caminho, conteudo):
    caminho.parent.mkdir(
        parents=True, exist_ok=True
    )

    caminho.write_bytes(
        conteudo.encode("utf-8")
    )


def salvar_csv(caminho, registros):
    if not registros:
        return

    caminho.parent.mkdir(
        parents=True, exist_ok=True
    )

    with caminho.open(
        "w", encoding="utf-8", newline=""
    ) as arquivo:

        escritor = csv.DictWriter(
            arquivo,
            fieldnames=list(registros[0].keys()),
        )

        escritor.writeheader()
        escritor.writerows(registros)


def gerar_prompts_caso(caso, template):
    diretorio = DIRETORIO_CODIGO / caso["id"]

    metadados = json.loads(
        carregar_texto(
            diretorio / "metadados_contexto.json"
        )
    )

    revisao = json.loads(
        carregar_texto(
            diretorio / "revisao_referencias.json"
        )
    )

    if metadados["caso_id"] != caso["id"]:
        raise ValueError(
            "Identificador dos metadados divergente."
        )

    if revisao["caso_id"] != caso["id"]:
        raise ValueError(
            "Identificador da revisão divergente."
        )

    metodo = carregar_texto(
        diretorio / "metodo_isolado.java"
    )

    condicao_a = carregar_texto(
        diretorio / "condicao_a.txt"
    )

    condicao_b = carregar_texto(
        diretorio / "condicao_b.txt"
    )

    if condicao_a != metodo:
        raise ValueError(
            "A condição A diverge do método original."
        )

    if metodo.strip() not in condicao_b:
        raise ValueError(
            "Método não encontrado na condição B."
        )

    smell = DEFINICOES[caso["smell"]]

    registros = []

    for condicao, codigo in [
        ("A", condicao_a),
        ("B", condicao_b),
    ]:

        prompt = template.substitute(
            code_smell=smell["nome"],
            definicao_smell=smell["definicao"],
            assinatura_metodo=caso["assinatura"],
            codigo=codigo,
        )

        destino = (
            DIRETORIO_PROMPTS
            / caso["identificador"]
            / f"condicao_{condicao.lower()}.txt"
        )

        salvar_texto(destino, prompt)

        registros.append({
            "identificador": caso["identificador"],
            "caso_id": caso["id"],
            "smell": smell["nome"],
            "condicao": condicao,
            "arquivo_prompt": destino.relative_to(
                RAIZ
            ).as_posix(),
            "linhas_codigo": len(codigo.splitlines()),
            "caracteres_codigo": len(codigo),
            "caracteres_prompt": len(prompt),
            "sha256_codigo": calcular_hash(codigo),
            "sha256_prompt": calcular_hash(prompt),
            "status_revisao": revisao["status"],
            "status": "pendente_validacao",
        })

        print(
            f'{caso["identificador"]} | '
            f'Condição {condicao} | '
            f'{len(prompt)} caracteres'
        )

    return registros


def gerar_plano_consultas():
    registros = []

    modelos = {
        "chatgpt": CASOS_PILOTO,
        "gemini": CASOS_PILOTO,
        "claude": [CASOS_PILOTO[0]],
    }

    for indice_modelo, (modelo, casos) in enumerate(
        modelos.items()
    ):

        ordem = 1

        for indice_caso, caso in enumerate(casos):

            if (indice_caso + indice_modelo) % 2 == 0:
                condicoes = ["A", "B"]
            else:
                condicoes = ["B", "A"]

            for condicao in condicoes:

                identificador = caso["identificador"]

                registros.append({
                    "consulta_id": (
                        f"{modelo}_{identificador}_"
                        f"{condicao}_R01"
                    ),
                    "plataforma": modelo,
                    "identificador": identificador,
                    "condicao": condicao,
                    "repeticao": 1,
                    "ordem": ordem,
                    "arquivo_prompt": (
                        f"prompts/piloto/"
                        f"{identificador}/"
                        f"condicao_{condicao.lower()}.txt"
                    ),
                    "status": "pendente_validacao",
                })

                ordem += 1

    return registros


def main():
    print("=== GERAÇÃO DOS PROMPTS DO PILOTO ===\n")

    template = Template(
        carregar_texto(ARQUIVO_TEMPLATE)
    )

    registros = []

    for caso in CASOS_PILOTO:
        registros.extend(
            gerar_prompts_caso(caso, template)
        )

    plano = gerar_plano_consultas()

    salvar_csv(ARQUIVO_REGISTRO, registros)
    salvar_csv(ARQUIVO_PLANO, plano)

    print("\n=== RESUMO ===")
    print(f"Casos piloto: {len(CASOS_PILOTO)}")
    print(f"Prompts gerados: {len(registros)}")
    print(f"Consultas planejadas: {len(plano)}")
    print("ChatGPT: 8 consultas")
    print("Gemini: 8 consultas")
    print("Claude: 2 consultas")

    print("\nArquivos gerados:")
    print(ARQUIVO_REGISTRO.relative_to(RAIZ))
    print(ARQUIVO_PLANO.relative_to(RAIZ))

    print(
        "\nPrompts pendentes de validação humana."
    )


if __name__ == "__main__":
    main()
