import json

from google import genai
from google.genai import types


MODELO_GEMINI = "gemini-3.6-flash"
COMBINACOES_VITORIA = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


def verificar_vencedor(tabuleiro):
    """Retorna X ou O quando há vencedor; caso contrário, retorna None."""
    for a, b, c in COMBINACOES_VITORIA:
        if tabuleiro[a] and tabuleiro[a] == tabuleiro[b] == tabuleiro[c]:
            return tabuleiro[a]
    return None


def obter_jogada_gemini(tabuleiro, api_key):
    """Pede ao Gemini uma jogada válida e retorna seu índice de 0 a 8."""
    if not api_key:
        raise RuntimeError("A chave da API Gemini não foi informada.")
    if len(tabuleiro) != 9:
        raise ValueError("O tabuleiro precisa ter nove casas.")

    casas_livres = [indice for indice, casa in enumerate(tabuleiro) if not casa]
    if not casas_livres:
        raise ValueError("Não há casas disponíveis.")

    linhas = [
        " | ".join(tabuleiro[linha * 3 : linha * 3 + 3][coluna] or "." for coluna in range(3))
        for linha in range(3)
    ]
    prompt = (
        "Você está jogando jogo da velha como O. Escolha a jogada mais estratégica, "
        "tentando vencer ou bloquear a vitória de X. Responda somente com linha e coluna "
        "de 0 a 2, contando a partir do canto superior esquerdo. "
        "Escolha apenas uma casa vazia (marcada com ponto).\n\n"
        f"Tabuleiro:\n{chr(10).join(linhas)}"
    )
    configuracao = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema={
            "type": "OBJECT",
            "properties": {
                "linha": {"type": "INTEGER"},
                "coluna": {"type": "INTEGER"},
            },
            "required": ["linha", "coluna"],
        },
    )
    cliente = genai.Client(api_key=api_key)
    resposta = cliente.models.generate_content(
        model=MODELO_GEMINI,
        contents=prompt,
        config=configuracao,
    )

    jogada = json.loads(resposta.text)
    linha = jogada["linha"]
    coluna = jogada["coluna"]
    if not isinstance(linha, int) or not isinstance(coluna, int) or not (0 <= linha < 3 and 0 <= coluna < 3):
        raise ValueError("O Gemini retornou uma posição inválida.")

    indice = linha * 3 + coluna
    if indice not in casas_livres:
        raise ValueError("O Gemini escolheu uma casa ocupada.")
    return indice
