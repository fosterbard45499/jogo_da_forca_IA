import json
import os
from google import genai
from google.genai import types

os.environ["GEMINI_API_KEY"] = "YOUR_API_KEY_HERE"

cliente = genai.Client()


def obter_palavra_e_dica(dificuldade):
    instrucoes = {
        "1": "palavra muito simples e curta (4 a 5 letras)",
        "2": "palavra de tamanho médio que aborda diversas temas (6 a 8 letras)",
        "3": "palavra longa ou complexa ue aborda diversas temas (9 ou mais letras)",
    }
    detalhe = instrucoes.get(dificuldade, instrucoes["2"])

    configuracao = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema={
            "type": "OBJECT",
            "properties": {
                "palavra": {"type": "STRING"},
                "dica": {"type": "STRING"},
            },
            "required": ["palavra", "dica"],
        },
    )

    resposta = cliente.models.generate_content(
        model="gemini-3.6-flash",
        contents=f"Gere uma {detalhe} em português sem acentos para um jogo da forca e uma dica sobre ela.",
        config=configuracao,
    )

    dados = json.loads(resposta.text)
    return dados["palavra"].upper(), dados["dica"]

def escolher_dificuldade():
    print("\n--- ESCOLHA A DIFICULDADE ---")
    print("1 - Fácil   (Palavras curtas | 8 tentativas)")
    print("2 - Médio   (Palavras médias | 6 tentativas)")
    print("3 - Difícil (Palavras difíceis | 4 tentativas)")

    while True:
        opcao = input("Opção (1, 2 ou 3): ").strip()
        if opcao in ["1", "2", "3"]:
            tentativas_por_nivel = {"1": 8, "2": 6, "3": 4}
            return opcao, tentativas_por_nivel[opcao]
        print("Opção inválida! Escolha 1, 2 ou 3.")

def jogar_forca():
    dificuldade, tentativas_disponiveis = escolher_dificuldade()

    print("\nGerando palavra e dica para o jogo da forca...")

    palavra, dica = obter_palavra_e_dica(dificuldade)

    letras_descobertas = ["_" for _ in palavra]
    letras_chutadas = set()

    print("\n--- JOGO DA FORCA ---")
    print(f"\nDica: {dica}")

    while tentativas_disponiveis > 0 and "_" in letras_descobertas:
        print(f"\npalavra: ({len(palavra)} letras ):", " ".join(letras_descobertas))
        print(f"tentativas_restantes: {tentativas_disponiveis}")
        print(f"letras_chutadas: {', '.join(sorted(letras_chutadas))}")

        chute = input("Digite uma letra: ").upper()

        if not chute.isalpha() or len(chute) != 1:
            print("Por favor digite apenas uma letra. ")
            continue
        if chute in letras_chutadas:
            print("Você já chutou essa letra. Tente outra.")
            continue

        letras_chutadas.add(chute)

        if chute in palavra:
            for index, letra in enumerate(palavra):
                if letra == chute:
                    letras_descobertas[index] = chute
            print(f"Muito bem!! A letra '{chute}' está na palvra.")
        else:
            tentativas_disponiveis -= 1
            print(f"A letra '{chute}' não está na palavra.'{tentativas_disponiveis}' tentativas restantes.")

    if "_" not in letras_descobertas:
        print(f"\nParabéns! Você adivinhou a palvra: {palavra}")
    else:
        print(f"\nVocê perdeu! A palavra era: {palavra}")

if __name__ == "__main__":
    jogar_forca()