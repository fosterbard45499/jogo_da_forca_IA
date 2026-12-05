import json
import unittest
import weakref
from types import SimpleNamespace
from unittest.mock import patch

from jogo_da_velha import obter_jogada_gemini, verificar_vencedor


class VerificarVencedorTest(unittest.TestCase):
    def test_reconhece_vitoria_horizontal_vertical_e_diagonal(self):
        for tabuleiro in (
            ["X", "X", "X", "O", "", "O", "", "", ""],
            ["O", "X", "", "O", "X", "", "O", "", "X"],
            ["X", "O", "", "", "X", "O", "", "", "X"],
        ):
            with self.subTest(tabuleiro=tabuleiro):
                self.assertEqual(verificar_vencedor(tabuleiro), "X" if tabuleiro[0] == "X" else "O")

    def test_retorna_none_em_partida_sem_vencedor(self):
        self.assertIsNone(verificar_vencedor(["X", "O", "X", "X", "O", "O", "O", "X", "X"]))


class ObterJogadaGeminiTest(unittest.TestCase):
    @patch("jogo_da_velha.genai.Client")
    def test_retorna_indice_da_jogada_valida(self, client_class):
        client_class.return_value.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps({"linha": 1, "coluna": 2})
        )

        indice = obter_jogada_gemini(["X", "O", "", "", "X", "", "O", "", ""], "chave-de-teste")

        self.assertEqual(indice, 5)

    @patch("jogo_da_velha.genai.Client")
    def test_mantem_cliente_vivo_durante_a_requisicao(self, client_class):
        class FakeModels:
            def __init__(self, client):
                self.client = weakref.ref(client)

            def generate_content(self, **kwargs):
                if self.client() is None:
                    raise RuntimeError("O cliente foi fechado antes da requisicao.")
                return SimpleNamespace(text=json.dumps({"linha": 1, "coluna": 2}))

        class FakeClient:
            def __init__(self, api_key):
                self.models = FakeModels(self)

        client_class.side_effect = FakeClient

        indice = obter_jogada_gemini(["X", "O", "", "", "X", "", "O", "", ""], "chave-de-teste")

        self.assertEqual(indice, 5)

    @patch("jogo_da_velha.genai.Client")
    def test_rejeita_casa_ocupada_escolhida_pelo_gemini(self, client_class):
        client_class.return_value.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps({"linha": 0, "coluna": 0})
        )

        with self.assertRaisesRegex(ValueError, "casa ocupada"):
            obter_jogada_gemini(["X", "", "", "", "", "", "", "", ""], "chave-de-teste")

    def test_nao_chama_gemini_sem_chave(self):
        with self.assertRaisesRegex(RuntimeError, "chave"):
            obter_jogada_gemini([""] * 9, None)


if __name__ == "__main__":
    unittest.main()
