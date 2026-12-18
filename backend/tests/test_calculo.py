"""
Testes do motor de cálculo, com dados inventados (sem rede).

Rodar (de dentro de backend/, com o .venv ativo):
    python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fast_start import calculo, regras  # noqa: E402


def vol(meta, real):
    return {"meta": meta, "realizado": real}


ESTRUTURA = [
    {"rota": "R1", "consultor": "Ana", "sv": "SV.G1.1", "nome_sv": "Sup Um", "gc": "G1"},
    {"rota": "R2", "consultor": "Beto", "sv": "SV.G1.1", "nome_sv": "Sup Um", "gc": "G1"},
    {"rota": "R3", "consultor": "Caio", "sv": "SV.G2.1", "nome_sv": "Sup Dois", "gc": "G2"},
    {"rota": "R4", "consultor": "Duda", "sv": "SV.G2.2", "nome_sv": "Sup Tres", "gc": "G2"},
]
CANAIS = {"rotas": {"R1": "Mista", "R2": "Mista", "R3": "Mista", "R4": "Segmentada"}, "supervisores": {}}


def volumes_iguais(pct_por_rota: dict) -> dict:
    """Todos os pilares da rota com meta 100 e realizado = pct."""
    pilares = [p for p in regras.PILARES if p != "missoes"] + ["refrigerantes"]
    return {r: {p: vol(100.0, pct) for p in pilares} for r, pct in pct_por_rota.items()}


class TestFaixas(unittest.TestCase):
    def test_limites(self):
        casos = {None: 0, 0: 0, 89.99: 0, 90: 2, 99.99: 2, 100: 3, 105: 3, 105.004: 3, 105.01: 5, 150: 5}
        for pct, pontos in casos.items():
            self.assertEqual(regras.pontos_da_faixa(pct), pontos, pct)


class TestCalculo(unittest.TestCase):
    def rodar(self, volumes, situacao=None, **ajustes):
        aj = {"canais": CANAIS, "missoes": {}, "confrontos": [], "pilares": {}, **ajustes}
        return calculo.calcular(ESTRUTURA, volumes, aj, situacao or {"202701": "fechado"})

    def pessoa(self, res, id_):
        return next(p for p in res["participantes"] if p["id"] == id_)

    def test_consultor_pontua_e_missoes_sem_dados(self):
        res = self.rodar({"202701": volumes_iguais({"R1": 101, "R2": 50, "R3": 92, "R4": 110})})
        mes = self.pessoa(res, "R1")["meses"]["202701"]
        self.assertEqual(mes["pilares"]["sabores"]["pontos"], 3)
        self.assertEqual(mes["pilares"]["missoes"]["situacao"], "sem_dados")
        self.assertEqual(mes["pontos"], 12)  # 4 pilares x 3 + missões 0
        self.assertFalse(mes["gatilho_pontos"])  # precisa de 15

    def test_missoes_do_config_pontuam(self):
        res = self.rodar({"202701": volumes_iguais({"R1": 101, "R2": 50, "R3": 92, "R4": 110})},
                         missoes={"202701": {"R1": 106}})
        mes = self.pessoa(res, "R1")["meses"]["202701"]
        self.assertEqual(mes["pontos"], 17)
        self.assertTrue(mes["elegivel"])

    def test_sv_soma_as_rotas_da_mesa(self):
        res = self.rodar({"202701": {"R1": {"sabores": vol(100, 120)}, "R2": {"sabores": vol(300, 240)}}})
        sabores = self.pessoa(res, "SV.G1.1")["meses"]["202701"]["pilares"]["sabores"]
        self.assertEqual((sabores["meta"], sabores["realizado"], sabores["pct"]), (400, 360, 90.0))
        self.assertEqual(sabores["pontos"], 2)

    def test_gc_at_troca_retornaveis_por_refri_single(self):
        self.assertEqual(calculo.pilares_do_cargo("gc", "202701", {}, "AT"),
                         ["sabores", "refri_single", "sucos", "powerade", "aperitivos"])

    def test_canal_do_sv_pela_maioria_e_empate(self):
        self.assertEqual(calculo.canal_do_sv("SV", ["Mista", "Mista", "Segmentada"], None)[0], "Mista")
        self.assertIsNone(calculo.canal_do_sv("SV", ["Mista", "Segmentada"], None)[0])
        self.assertEqual(calculo.canal_do_sv("SV", ["Mista", "Segmentada"], "Segmentada")[0], "Segmentada")

    def test_rota_sem_canal_soma_no_sv_mas_nao_pontua(self):
        canais = {"rotas": {"R1": "Mista"}, "supervisores": {}}
        res = self.rodar({"202701": {"R1": {"sabores": vol(100, 100)}, "R2": {"sabores": vol(100, 50)}}}, canais=canais)
        self.assertIsNone(self.pessoa(res, "R2")["cargo"])
        self.assertEqual(self.pessoa(res, "SV.G1.1")["meses"]["202701"]["pilares"]["sabores"]["realizado"], 150)

    def test_confronto_da_5_pontos_ao_vencedor_so_com_mes_fechado(self):
        confronto = [{"mes": "202701", "desafiante": "SV.G1.1", "desafiado": "SV.G2.1", "pilar": "sucos"}]
        volumes = {"202701": volumes_iguais({"R1": 100, "R2": 100, "R3": 95, "R4": 100})}
        res = self.rodar(volumes, confrontos=confronto)
        self.assertEqual(res["confrontos"][0]["vencedor"], "SV.G1.1")
        self.assertEqual(self.pessoa(res, "SV.G1.1")["meses"]["202701"]["pontos_confrontos"], 5)
        res = self.rodar(volumes, {"202701": "parcial"}, confrontos=confronto)
        self.assertEqual(res["confrontos"][0]["liderando"], "SV.G1.1")
        self.assertEqual(self.pessoa(res, "SV.G1.1")["meses"]["202701"]["pontos_confrontos"], 0)

    def test_confronto_entre_canais_diferentes_e_invalido(self):
        confronto = [{"mes": "202701", "desafiante": "SV.G1.1", "desafiado": "SV.G2.2", "pilar": "sucos"}]
        res = self.rodar({"202701": volumes_iguais({"R1": 100})}, confrontos=confronto)
        self.assertEqual(res["confrontos"][0]["situacao"], "invalido")

    def test_ranking_gc_desempata_por_refrigerantes(self):
        v = volumes_iguais({"R1": 100, "R2": 100, "R3": 100, "R4": 100})
        v["R3"]["refrigerantes"] = vol(100, 120)  # G2 com mais % de Refri
        res = self.rodar({"202701": v})
        self.assertEqual([l["id"] for l in res["ranking"]["gc"]], ["G2", "G1"])

    def test_gatilho_gc_70_pontos_no_acumulado(self):
        meses = {m: "fechado" for m in regras.MESES_DO_INCENTIVO}
        v = {m: volumes_iguais({"R1": 110, "R2": 110, "R3": 100, "R4": 100}) for m in meses}
        res = self.rodar(v, meses)
        g1, g2 = self.pessoa(res, "G1")["acumulado"], self.pessoa(res, "G2")["acumulado"]
        self.assertEqual(g1["pontos"], 100)   # 5 pilares x 5 pontos x 4 meses
        self.assertTrue(g1["elegivel"])
        self.assertEqual(g2["pontos"], 60)    # 5 x 3 x 4: abaixo de 70
        self.assertFalse(g2["elegivel"])
        self.assertEqual(res["ranking"]["gc"][0]["premio"], regras.PREMIOS["gc"][1])
        self.assertIsNone(res["ranking"]["gc"][1]["posicao_oficial"])


if __name__ == "__main__":
    unittest.main()
