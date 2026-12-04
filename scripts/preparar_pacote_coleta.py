
"""
Prepara o pacote de coleta principal do experimento.

O pacote reúne os prompts experimentais, o registro de consultas,
a interface de coleta e as instruções de execução.

Os rótulos de referência e os demais dados internos da pesquisa
não são incluídos, preservando o cegamento durante a coleta.
"""

import argparse
import csv
import hashlib
import io
import zipfile

from pathlib import Path
from collections import Counter, defaultdict

from interface_coleta import OBRIGATORIOS


# ============================================================
# Configurações do experimento
# ============================================================

RAIZ = Path(__file__).resolve().parents[1]

DIRETORIO_AMOSTRAS = RAIZ / "dados" / "amostras"
DIRETORIO_PACOTES = RAIZ / "pacotes_coleta"

ARQUIVO_REGISTRO = "registro_coleta_principal_preliminar.csv"
ARQUIVO_PROMPTS = "registro_prompts_principal.csv"

NOME_PACOTE = "coleta_principal.zip"

PLATAFORMAS = ("chatgpt", "gemini", "claude")

TOTAL_CASOS = 20
TOTAL_PROMPTS = TOTAL_CASOS * 2
TOTAL_CONSULTAS = TOTAL_PROMPTS * len(PLATAFORMAS)

LIMITE_CARACTERES = 100_000


# ============================================================
# Leitura e serialização dos registros
# ============================================================

def ler_csv(nome):
    """Carrega os registros de um arquivo CSV da amostra."""

    caminho = DIRETORIO_AMOSTRAS / nome

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {caminho}"
        )

    with caminho.open(
        encoding="utf-8-sig",
        newline=""
    ) as arquivo:
        registros = list(csv.DictReader(arquivo))

    if not registros:
        raise ValueError(f"Arquivo vazio: {caminho}")

    return registros


def serializar_csv(registros):
    """Converte os registros em bytes para inclusão no ZIP."""

    buffer = io.StringIO(newline="")

    escritor = csv.DictWriter(
        buffer,
        fieldnames=list(registros[0])
    )

    escritor.writeheader()
    escritor.writerows(registros)

    return buffer.getvalue().encode("utf-8-sig")


# ============================================================
# Validação do planejamento experimental
# ============================================================

def validar_planejamento(registros, prompts):
    """
    Verifica a integridade do planejamento experimental.

    Garante a quantidade esperada de consultas, a unicidade
    dos identificadores e a preservação dos pares A e B.
    """

    mapa_prompts = {
        registro["arquivo_prompt"]: registro
        for registro in prompts
    }

    if (
        len(prompts) != TOTAL_PROMPTS
        or len(mapa_prompts) != TOTAL_PROMPTS
    ):
        raise ValueError(
            "Quantidade incorreta ou duplicidade de prompts."
        )

    ids_consultas = {
        registro["consulta_id"]
        for registro in registros
    }

    if (
        len(registros) != TOTAL_CONSULTAS
        or len(ids_consultas) != TOTAL_CONSULTAS
    ):
        raise ValueError(
            "Quantidade incorreta ou duplicidade de consultas."
        )

    distribuicao = Counter(
        registro["plataforma"]
        for registro in registros
    )

    distribuicao_esperada = {
        plataforma: TOTAL_PROMPTS
        for plataforma in PLATAFORMAS
    }

    if distribuicao != distribuicao_esperada:
        raise ValueError(
            "Distribuição incorreta das consultas por plataforma."
        )

    grupos = defaultdict(list)

    for registro in registros:

        if not OBRIGATORIOS.issubset(registro):
            raise ValueError(
                "O registro possui campos obrigatórios ausentes."
            )

        if registro["status"] != "pendente_validacao":
            raise ValueError(
                "O registro não está em seu estado inicial."
            )

        campos_coleta = (
            "modelo",
            "modo",
            "pesquisador",
            "data_hora"
        )

        if any(registro[campo] for campo in campos_coleta):
            raise ValueError(
                "O registro contém dados de uma coleta anterior."
            )

        chave = (
            registro["plataforma"],
            registro["identificador"]
        )

        grupos[chave].append(registro)

    total_grupos = TOTAL_CASOS * len(PLATAFORMAS)

    if len(grupos) != total_grupos:
        raise ValueError(
            "Quantidade incorreta de pares experimentais."
        )

    # Cada caso deve possuir exatamente uma consulta por condição
    # experimental em cada plataforma.
    for chave, consultas in grupos.items():

        condicoes = {
            consulta["condicao"]
            for consulta in consultas
        }

        if len(consultas) != 2 or condicoes != {"A", "B"}:
            raise ValueError(
                f"Par experimental inválido: {chave}"
            )

    identificadores = {
        identificador
        for _, identificador in grupos
    }

    if len(identificadores) != TOTAL_CASOS:
        raise ValueError(
            "Quantidade incorreta de casos experimentais."
        )

    return mapa_prompts


# ============================================================
# Validação dos arquivos de prompt
# ============================================================

def carregar_prompts(registros, mapa_prompts):
    """
    Carrega e valida os prompts experimentais.

    A verificação SHA-256 garante que os arquivos incluídos
    no pacote correspondam aos prompts originalmente gerados.
    """

    arquivos = {}

    identificadores_validos = {
        f"M{indice:02}"
        for indice in range(1, TOTAL_CASOS + 1)
    }

    for registro in registros:

        identificador = registro["identificador"]
        condicao = registro["condicao"]
        plataforma = registro["plataforma"]
        consulta_id = registro["consulta_id"]

        caminho_relativo = registro["arquivo_prompt"]

        if identificador not in identificadores_validos:
            raise ValueError(
                f"Identificador inválido: {identificador}"
            )

        caminho_esperado = (
            f"prompts/principal/{identificador}/"
            f"condicao_{condicao.lower()}.txt"
        )

        if caminho_relativo != caminho_esperado:
            raise ValueError(
                f"Caminho de prompt inválido: {caminho_relativo}"
            )

        resposta_esperada = (
            f"respostas/principal/{plataforma}/"
            f"{consulta_id}.txt"
        )

        if registro["arquivo_resposta"] != resposta_esperada:
            raise ValueError(
                f"Caminho de resposta inválido: {consulta_id}"
            )

        # O mesmo prompt é utilizado nas três plataformas.
        # Evita leituras e validações redundantes.
        if caminho_relativo in arquivos:
            continue

        caminho = RAIZ / caminho_relativo

        if not caminho.is_file():
            raise FileNotFoundError(
                f"Prompt não encontrado: {caminho}"
            )

        if caminho_relativo not in mapa_prompts:
            raise ValueError(
                f"Prompt ausente no registro: {caminho_relativo}"
            )

        conteudo = caminho.read_bytes()

        hash_atual = hashlib.sha256(conteudo).hexdigest()

        hash_esperado = mapa_prompts[
            caminho_relativo
        ]["sha256_prompt"]

        if hash_atual != hash_esperado:
            raise ValueError(
                f"Prompt alterado: {caminho_relativo}"
            )

        quantidade_caracteres = len(
            conteudo.decode("utf-8")
        )

        if quantidade_caracteres > LIMITE_CARACTERES:
            raise ValueError(
                f"Prompt excede o limite experimental: "
                f"{caminho_relativo}"
            )

        arquivos[caminho_relativo] = conteudo

    if set(arquivos) != set(mapa_prompts):
        raise ValueError(
            "Divergência entre os prompts registrados e utilizados."
        )

    return arquivos


# ============================================================
# Liberação da coleta
# ============================================================

def validar_liberacao(prompts):
    """
    Impede a liberação da coleta antes da conclusão da revisão
    humana e da confirmação das condições experimentais.
    """

    for registro in prompts:

        if registro["status_revisao"] != "validado":
            raise ValueError(
                "Revisão humana pendente: "
                + registro["identificador"]
            )

    confirmacao = input(
        "\nOs contextos finais foram revisados e os limites "
        "confirmados nas três plataformas?\n"
        "Digite SIM para liberar a coleta: "
    )

    if confirmacao.strip() != "SIM":
        raise SystemExit("Liberação cancelada.")


# ============================================================
# Preparação da interface e das instruções
# ============================================================

def carregar_interface():
    """
    Prepara uma cópia da interface dedicada à coleta principal.

    A interface original do projeto permanece inalterada.
    """

    caminho = RAIZ / "scripts" / "interface_coleta.py"

    interface = caminho.read_text(encoding="utf-8-sig")

    interface = interface.replace(
        "tk.StringVar(value='piloto')",
        "tk.StringVar(value='principal')"
    )

    interface = interface.replace(
        "('piloto','principal')",
        "('principal',)"
    )

    return interface


def gerar_instrucoes(liberado):
    """Gera as instruções operacionais do pacote de coleta."""

    situacao = (
        "LIBERADA: coleta autorizada pelos pesquisadores."
        if liberado
        else "PRELIMINAR: não realizar consultas reais."
    )

    return f"""COLETA PRINCIPAL DO EXPERIMENTO

{situacao}

1. REQUISITOS

- Python 3 com suporte ao Tkinter.
- Navegador com acesso às plataformas utilizadas.
- Pacote completamente extraído em uma pasta local.

2. EXECUÇÃO

Execute o arquivo iniciar.bat ou utilize o comando:

    python scripts/interface_coleta.py

Selecione a plataforma, informe o modelo exato, o modo de
execução e o identificador do pesquisador.

3. PROCEDIMENTO EXPERIMENTAL

- Respeite a ordem das consultas apresentada pela interface.
- Utilize uma nova conversa para cada consulta.
- Desative memória e ferramentas adicionais quando possível.
- Copie e envie o prompt sem realizar modificações.
- Copie integralmente a resposta produzida pelo modelo.
- Registre a resposta utilizando a interface de coleta.
- Não edite ou interprete as respostas durante a coleta.

4. OCORRÊNCIAS

Em caso de falha ou limite de utilização, registre a
ocorrência na interface e comunique a equipe de pesquisa.

Não repita consultas sem a devida revisão do registro.

5. ENTREGA DOS RESULTADOS

Ao concluir a coleta, disponibilize os seguintes arquivos:

- dados/amostras/registro_coleta_principal.csv
- respostas/principal/

Preserve os arquivos originais e os registros de backup.

6. CUIDADOS

- Não execute duas instâncias simultâneas da interface.
- Não modifique os prompts.
- Não edite o registro CSV utilizando planilhas eletrônicas.
- Não altere os modelos ou modos durante uma sessão.
"""


def gerar_inicializador():
    """Gera o inicializador da interface para Windows."""

    return (
        "@echo off\r\n"
        'cd /d "%~dp0"\r\n'
        "python scripts\\interface_coleta.py\r\n"
        "pause\r\n"
    )


# ============================================================
# Geração do pacote experimental
# ============================================================

def gerar_pacote(registros, arquivos, liberado):
    """
    Gera um pacote independente para execução da coleta.

    Somente os arquivos necessários à coleta são incluídos.
    Dados de referência, rótulos, resultados anteriores e
    configurações internas permanecem no projeto original.
    """

    etapa = "liberados" if liberado else "preliminares"

    diretorio = DIRETORIO_PACOTES / etapa

    diretorio.mkdir(
        parents=True,
        exist_ok=True
    )

    destino = diretorio / NOME_PACOTE

    # Evita sobrescrever pacotes anteriormente gerados.
    if destino.exists():
        raise FileExistsError(
            f"Pacote já existente: {destino}. "
            "Preserve ou mova o arquivo antes de gerar outro."
        )

    # Preserva a ordem experimental original de cada plataforma.
    registros_ordenados = sorted(
        registros,
        key=lambda registro: (
            registro["plataforma"],
            int(registro["ordem"])
        )
    )

    for plataforma in PLATAFORMAS:

        ordens = [
            int(registro["ordem"])
            for registro in registros_ordenados
            if registro["plataforma"] == plataforma
        ]

        if ordens != list(range(1, TOTAL_PROMPTS + 1)):
            raise ValueError(
                f"Ordem experimental inválida: {plataforma}"
            )

    # O pacote preliminar não possui o registro definitivo
    # esperado pela interface, impedindo o início da coleta.
    nome_registro = (
        "registro_coleta_principal.csv"
        if liberado
        else ARQUIVO_REGISTRO
    )

    interface = carregar_interface()
    instrucoes = gerar_instrucoes(liberado)

    with zipfile.ZipFile(
        destino,
        mode="x",
        compression=zipfile.ZIP_DEFLATED
    ) as pacote:

        pacote.writestr(
            "LEIA-ME.txt",
            instrucoes
        )

        pacote.writestr(
            "scripts/interface_coleta.py",
            interface
        )

        pacote.writestr(
            "iniciar.bat",
            gerar_inicializador()
        )

        pacote.writestr(
            f"dados/amostras/{nome_registro}",
            serializar_csv(registros_ordenados)
        )

        for caminho, conteudo in sorted(arquivos.items()):

            pacote.writestr(
                caminho,
                conteudo
            )

    return destino


# ============================================================
# Execução principal
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Prepara o pacote de coleta principal "
            "do experimento."
        )
    )

    parser.add_argument(
        "--liberar",
        action="store_true",
        help=(
            "Libera a coleta após a revisão humana "
            "e a validação das plataformas."
        )
    )

    args = parser.parse_args()

    print("=== PREPARAÇÃO DO PACOTE DE COLETA ===\n")

    registros = ler_csv(ARQUIVO_REGISTRO)
    prompts = ler_csv(ARQUIVO_PROMPTS)

    mapa_prompts = validar_planejamento(
        registros,
        prompts
    )

    print("Planejamento experimental validado.")

    arquivos = carregar_prompts(
        registros,
        mapa_prompts
    )

    print("Integridade dos prompts verificada.")

    if args.liberar:
        validar_liberacao(prompts)

    destino = gerar_pacote(
        registros,
        arquivos,
        args.liberar
    )

    print("\n=== RESUMO ===\n")

    print(f"Casos experimentais: {TOTAL_CASOS}")
    print(f"Prompts incluídos: {len(arquivos)}")
    print(f"Consultas planejadas: {len(registros)}")

    for plataforma in PLATAFORMAS:
        quantidade = sum(
            registro["plataforma"] == plataforma
            for registro in registros
        )
        print(f"{plataforma}: {quantidade} consultas")

    print(
        f"\nPacote gerado: {destino.relative_to(RAIZ)}"
    )

    if args.liberar:
        print("\nStatus: coleta liberada.")
    else:
        print("\nStatus: pacote preliminar.")
        print("A coleta permanece bloqueada até a validação final.")


if __name__ == "__main__":
    main()
