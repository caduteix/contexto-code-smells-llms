
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest

from contextlib import redirect_stdout
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

from consolidar_coletas import consolidar, CAMPOS, REGISTRO, PLANO
from processar_respostas import processar
from calcular_metricas import calcular, salvar


def gravar_csv(caminho, linhas, campos=None):
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo,
            fieldnames=campos or list(linhas[0])
        )
        escritor.writeheader()
        escritor.writerows(linhas)


def sha256(conteudo):
    return hashlib.sha256(conteudo).hexdigest()


class TestFluxoExperimental(unittest.TestCase):

    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)

        self.raiz = Path(temporario.name)
        self.fontes = [
            self.raiz / "fonte_01",
            self.raiz / "fonte_02"
        ]
        self.destino = self.raiz / "consolidada"

        self.preparar_dados()

    def preparar_dados(self):
        amostra = []
        rotulos = []
        prompts = []
        plano = []
        registros = [[], []]

        contador = 0

        for smell in ("feature_envy", "long_method"):
            for rotulo in (0, 1):
                for indice in range(5):
                    contador += 1

                    identificador = f"E{contador:02d}"
                    caso_id = f"sintetico_{contador}"
                    classe = "positivo" if rotulo else "negativo"

                    amostra.append({
                        "caso_id": caso_id,
                        "estrato": f"{smell}_{classe}"
                    })

                    rotulos.append({
                        "caso_id": caso_id,
                        "smell": smell,
                        "rotulo_referencia": rotulo
                    })

                    for condicao in ("A", "B"):
                        arquivo_prompt = (
                            f"prompts/{identificador}_{condicao}.txt"
                        )

                        caminho_prompt = self.raiz / arquivo_prompt
                        caminho_prompt.parent.mkdir(
                            parents=True, exist_ok=True
                        )

                        bruto_prompt = (
                            f"Prompt sintetico {identificador} {condicao}"
                        ).encode("utf-8")

                        caminho_prompt.write_bytes(bruto_prompt)

                        prompts.append({
                            "identificador": identificador,
                            "caso_id": caso_id,
                            "smell": smell,
                            "condicao": condicao,
                            "arquivo_prompt": arquivo_prompt
                        })

                        for plataforma in (
                            "chatgpt", "gemini", "claude"
                        ):
                            consulta_id = (
                                f"{plataforma}_{identificador}_"
                                f"{condicao}_R01"
                            )

                            consulta = {
                                "consulta_id": consulta_id,
                                "plataforma": plataforma,
                                "identificador": identificador,
                                "condicao": condicao,
                                "repeticao": "1",
                                "ordem": "1" if condicao == "A" else "2",
                                "arquivo_prompt": arquivo_prompt
                            }

                            plano.append(consulta)

                            arquivo_resposta = (
                                f"respostas/principal/{plataforma}/"
                                f"{consulta_id}.txt"
                            )

                            responsavel = contador % 2

                            for numero, fonte in enumerate(self.fontes):
                                registro = dict.fromkeys(CAMPOS, "")
                                registro.update(consulta)
                                registro["arquivo_resposta"] = arquivo_resposta
                                registro["status"] = "pendente"

                                if numero == responsavel:
                                    # Condicao A: sempre indica presenca.
                                    # Condicao B: classificacao correta.
                                    predicao = (
                                        True if condicao == "A"
                                        else bool(rotulo)
                                    )

                                    resposta = json.dumps({
                                        "present": predicao,
                                        "justification": "Resposta sintetica"
                                    }).encode("utf-8")

                                    caminho = fonte / arquivo_resposta
                                    caminho.parent.mkdir(
                                        parents=True, exist_ok=True
                                    )
                                    caminho.write_bytes(resposta)

                                    registro.update({
                                        "modelo": f"{plataforma}_teste",
                                        "modo": "teste",
                                        "pesquisador": f"pesquisador_{numero}",
                                        "data_hora": "2026-01-01T10:00:00",
                                        "status": "concluida",
                                        "sha256_prompt": sha256(bruto_prompt),
                                        "sha256_resposta": sha256(resposta)
                                    })

                                registros[numero].append(registro)

        pasta = self.raiz / "dados" / "amostras"

        gravar_csv(pasta / "amostra_principal.csv", amostra)
        gravar_csv(pasta / "registro_prompts_principal.csv", prompts)
        gravar_csv(self.raiz / PLANO, plano)

        gravar_csv(
            self.raiz / "dados/processados/casos_consolidados.csv",
            rotulos
        )

        for fonte, registro in zip(self.fontes, registros):
            gravar_csv(fonte / REGISTRO, registro, CAMPOS)

    def test_fluxo_completo(self):
        with redirect_stdout(io.StringIO()):
            consolidar(
                self.raiz,
                self.fontes,
                self.destino
            )

            processar(self.destino, "principal")

            respostas = (
                self.destino
                / "resultados/principal/respostas_processadas.csv"
            )

            tabelas = calcular(
                self.raiz,
                respostas,
                "principal"
            )

            salvar(
                tabelas,
                self.destino / "resultados/principal/metricas"
            )

        self.assertTrue(respostas.exists())

        self.assertEqual(
            len(list(self.destino.glob("respostas/**/*.txt"))),
            120
        )

        self.assertEqual(len(tabelas["metricas_por_condicao"]), 12)
        self.assertEqual(len(tabelas["comparacao_condicoes"]), 6)
        self.assertEqual(len(tabelas["transicoes_pareadas"]), 6)
        self.assertEqual(len(tabelas["perdas_pareamento"]), 0)

        for resultado in tabelas["metricas_por_condicao"]:
            self.assertEqual(resultado["n_pares_validos"], 10)
            self.assertEqual(resultado["vp"], 5)
            self.assertEqual(resultado["fn"], 0)
            self.assertAlmostEqual(resultado["recall"], 1.0)

            if resultado["condicao"] == "A":
                self.assertEqual(resultado["fp"], 5)
                self.assertEqual(resultado["vn"], 0)
                self.assertAlmostEqual(resultado["fpr"], 1.0)
                self.assertAlmostEqual(resultado["precisao"], 0.5)
                self.assertAlmostEqual(resultado["f1"], 2 / 3)

            else:
                self.assertEqual(resultado["fp"], 0)
                self.assertEqual(resultado["vn"], 5)
                self.assertAlmostEqual(resultado["fpr"], 0.0)
                self.assertAlmostEqual(resultado["precisao"], 1.0)
                self.assertAlmostEqual(resultado["f1"], 1.0)

        for resultado in tabelas["comparacao_condicoes"]:
            self.assertAlmostEqual(resultado["delta_fpr_pp"], -100)

        for resultado in tabelas["transicoes_pareadas"]:
            self.assertEqual(resultado["fp_vn"], 5)
            self.assertEqual(resultado["vn_fp"], 0)
            self.assertEqual(resultado["fp_fp"], 0)
            self.assertEqual(resultado["vn_vn"], 0)

    def test_hash_divergente(self):
        resposta = next(
            self.fontes[0].glob("respostas/**/*.txt")
        )

        resposta.write_text("Conteudo adulterado", encoding="utf-8")

        with redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):
                consolidar(
                    self.raiz,
                    self.fontes,
                    self.destino
                )

        self.assertFalse(self.destino.exists())

    def test_protecao_sobrescrita(self):
        self.destino.mkdir()

        with self.assertRaises(ValueError):
            consolidar(
                self.raiz,
                self.fontes,
                self.destino
            )


if __name__ == "__main__":
    unittest.main()
