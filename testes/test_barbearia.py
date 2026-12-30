import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import barbearia


class TestBarbearia(unittest.TestCase):
    def setUp(self):
        self.conn = barbearia.conectar(":memory:")
        barbearia.montar_exemplo(self.conn)
        self.hoje = datetime.now().date().isoformat()

    def test_mesmo_barbeiro_sem_conflito(self):
        with self.assertRaises(ValueError):
            barbearia.agendar(self.conn, "Cliente X", "rafa", "barba", self.hoje, "09:20")

    def test_servico_longo_bloqueia_seguinte(self):
        livres = barbearia.horarios_livres(self.conn, "rafa", "corte", self.hoje)
        self.assertNotIn("10:30", livres)
        self.assertIn("11:20", livres)

    def test_almoco_bloqueado(self):
        with self.assertRaises(ValueError):
            barbearia.agendar(self.conn, "Cliente X", "leo", "corte", self.hoje, "12:30")

    def test_cancelamento_libera_horario(self):
        agendamento = barbearia.agendar(self.conn, "Cliente X", "leo", "barba", self.hoje, "15:00")
        barbearia.cancelar(self.conn, agendamento, "cliente remarcou")
        novo = barbearia.agendar(self.conn, "Cliente Y", "leo", "barba", self.hoje, "15:00")
        self.assertNotEqual(agendamento, novo)

    def test_relatorio_exige_master_e_mostra_falta(self):
        with self.assertRaises(PermissionError):
            barbearia.relatorio_dia(self.conn, "errada")
        r = barbearia.relatorio_dia(self.conn, "master123")
        self.assertEqual(r["atendimentos"], 2)
        self.assertEqual(r["receita_centavos"], 10000)
        self.assertEqual(r["faltas"][0]["cliente"], "Cliente Exemplo D")

    def test_folga_do_barbeiro(self):
        # Rafael folga segunda (0). Acha a próxima segunda.
        dia = datetime.now().date()
        while dia.weekday() != 0:
            dia += timedelta(days=1)
        with self.assertRaises(ValueError):
            barbearia.agendar(self.conn, "Cliente X", "rafa", "corte", dia.isoformat(), "09:00")


if __name__ == "__main__":
    unittest.main()
