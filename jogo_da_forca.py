import json
import os
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog

from google import genai
from google.genai import errors
from google.genai import types

from jogo_da_velha import obter_jogada_gemini, verificar_vencedor


def obter_palavra_e_dica(dificuldade, api_key=None):
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("É necessário informar uma chave válida da API Gemini.")

    cliente = genai.Client(api_key=api_key)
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


class JogoDaForcaApp:
    CORES = {
        "fundo": "#101820",
        "painel": "#1b2935",
        "painel_secundario": "#243746",
        "texto": "#f4f7fa",
        "texto_secundario": "#a9bac8",
        "destaque": "#55e0c1",
        "erro": "#ff7185",
    }
    CORES_DIFICULDADE = {
        "Fácil": "#55e0c1",
        "Médio": "#f4c95d",
        "Difícil": "#ff7185",
    }
    DIFICULDADES = {
        "Fácil": ("1", 8, "Palavras curtas"),
        "Médio": ("2", 6, "Palavras de tamanho médio"),
        "Difícil": ("3", 4, "Palavras longas"),
    }
    ALFABETO = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def __init__(self, root):
        self.root = root
        self.root.title("Jogo da Forca")
        self.root.geometry("900x760")
        self.root.minsize(760, 680)
        self.root.configure(bg=self.CORES["fundo"])
        self.root.bind("<KeyPress>", self.on_key_press)

        self.api_key = os.getenv("GEMINI_API_KEY")
        self.velha_partida_id = 0
        self.velha_modo = None
        self.velha_tabuleiro = [""] * 9
        self.velha_turno = "X"
        self.velha_fim_de_jogo = False
        self.velha_carregando = False
        self.velha_mensagem = ""
        self.frame = None
        self.dificuldade = None
        self.palavra = ""
        self.dica = ""
        self.letras_descobertas = []
        self.letras_chutadas = set()
        self.tentativas_maximas = 0
        self.tentativas_restantes = 0
        self.carregando = False
        self.fim_de_jogo = False
        self.mensagem = ""
        self.teclado_ativo = False

        self.mostrar_menu()

    def limpar_janela(self):
        if self.frame:
            self.frame.destroy()
        self.frame = tk.Frame(self.root, bg=self.CORES["fundo"])
        self.frame.pack(fill="both", expand=True, padx=36, pady=28)

    def criar_botao(self, parent, texto, comando, principal=False, state=tk.NORMAL, cor=None):
        cor = cor or (self.CORES["destaque"] if principal else self.CORES["painel_secundario"])
        cor_texto = self.CORES["fundo"] if principal or cor != self.CORES["painel_secundario"] else self.CORES["texto"]
        return tk.Button(
            parent,
            text=texto,
            command=comando,
            state=state,
            bg=cor,
            fg=cor_texto,
            activebackground=cor,
            activeforeground=cor_texto,
            disabledforeground=self.CORES["texto_secundario"],
            relief="flat",
            bd=0,
            cursor="hand2",
            font=("Segoe UI", 12, "bold"),
            padx=22,
            pady=12,
        )

    def criar_rotulo(self, parent, texto, tamanho=12, cor=None, peso="normal", **opcoes):
        return tk.Label(
            parent,
            text=texto,
            bg=opcoes.pop("bg", self.CORES["fundo"]),
            fg=cor or self.CORES["texto"],
            font=("Segoe UI", tamanho, peso),
            **opcoes,
        )

    def mostrar_menu(self):
        self.carregando = False
        self.teclado_ativo = False
        self.velha_partida_id += 1
        self.velha_carregando = False
        self.limpar_janela()
        self.criar_rotulo(self.frame, "CENTRAL DE", 18, self.CORES["texto_secundario"], "bold").pack(pady=(70, 0))
        self.criar_rotulo(self.frame, "JOGOS", 56, self.CORES["destaque"], "bold").pack()
        self.criar_rotulo(
            self.frame,
            "Escolha um jogo para começar.",
            13,
            self.CORES["texto_secundario"],
        ).pack(pady=(8, 30))
        self.criar_botao(self.frame, "JOGO DA VELHA", self.mostrar_modos_velha, principal=True).pack(fill="x", pady=7)
        self.criar_botao(self.frame, "JOGO DA FORCA", self.mostrar_dificuldades).pack(fill="x", pady=7)
        self.criar_rotulo(
            self.frame,
            "Jogue com outra pessoa ou desafie o Gemini.",
            10,
            self.CORES["texto_secundario"],
        ).pack(pady=23)

    def mostrar_modos_velha(self):
        self.teclado_ativo = False
        self.limpar_janela()
        self.criar_rotulo(self.frame, "JOGO DA VELHA", 28, self.CORES["destaque"], "bold").pack(pady=(88, 8))
        self.criar_rotulo(
            self.frame,
            "Escolha como quer jogar.",
            13,
            self.CORES["texto_secundario"],
        ).pack(pady=(0, 30))
        self.criar_botao(
            self.frame,
            "MULTIPLAYER LOCAL",
            lambda: self.iniciar_velha("local"),
            principal=True,
        ).pack(fill="x", pady=7)
        self.criar_botao(
            self.frame,
            "CONTRA O GEMINI",
            lambda: self.iniciar_velha("gemini"),
        ).pack(fill="x", pady=7)
        self.criar_botao(self.frame, "VOLTAR AOS JOGOS", self.mostrar_menu).pack(pady=25)

    def solicitar_chave_api(self):
        if self.api_key:
            return self.api_key

        chave = simpledialog.askstring(
            "Chave da API Gemini",
            "Cole sua chave da API Gemini. A entrada ficará oculta:",
            show="*",
            parent=self.root,
        )
        if chave is None:
            return None

        chave = chave.strip()
        if not chave:
            messagebox.showwarning(
                "Chave necessária",
                "Informe uma chave da API para usar os recursos do Gemini.",
                parent=self.root,
            )
            return None

        self.api_key = chave
        return self.api_key

    def mostrar_dificuldades(self):
        self.teclado_ativo = False
        self.limpar_janela()
        self.criar_rotulo(self.frame, "ESCOLHA A DIFICULDADE", 25, self.CORES["texto"], "bold").pack(pady=(70, 8))
        self.criar_rotulo(self.frame, "Cada nível altera o tamanho da palavra e suas tentativas.", 12, self.CORES["texto_secundario"]).pack(pady=(0, 30))

        for nome, (_, tentativas, descricao) in self.DIFICULDADES.items():
            self.criar_botao(
                self.frame,
                f"{nome.upper()}  -  {descricao}  |  {tentativas} tentativas",
                lambda nivel=nome: self.iniciar_partida(nivel),
                cor=self.CORES_DIFICULDADE[nome],
            ).pack(fill="x", pady=7, ipady=3)

        self.criar_botao(self.frame, "VOLTAR", self.mostrar_menu).pack(pady=25)

    def iniciar_partida(self, nivel):
        if not self.solicitar_chave_api():
            self.mostrar_dificuldades()
            return

        codigo, tentativas, _ = self.DIFICULDADES[nivel]
        self.dificuldade = nivel
        self.palavra = ""
        self.dica = ""
        self.letras_descobertas = []
        self.letras_chutadas = set()
        self.tentativas_maximas = tentativas
        self.tentativas_restantes = tentativas
        self.carregando = True
        self.fim_de_jogo = False
        self.mensagem = "Gerando uma palavra e uma dica..."
        self.mostrar_partida()

        thread = threading.Thread(target=self.gerar_palavra, args=(codigo,), daemon=True)
        thread.start()

    def iniciar_velha(self, modo):
        if modo == "gemini" and not self.solicitar_chave_api():
            self.mostrar_modos_velha()
            return

        self.velha_partida_id += 1
        self.velha_modo = modo
        self.velha_tabuleiro = [""] * 9
        self.velha_turno = "X"
        self.velha_fim_de_jogo = False
        self.velha_carregando = False
        self.velha_mensagem = "Sua vez: jogue com X." if modo == "gemini" else "Vez de X."
        self.mostrar_velha()

    def mostrar_velha(self):
        self.teclado_ativo = False
        self.limpar_janela()

        topo = tk.Frame(self.frame, bg=self.CORES["fundo"])
        topo.pack(fill="x")
        self.criar_botao(topo, "MENU", self.mostrar_menu).pack(side="left")
        modo = "MULTIPLAYER LOCAL" if self.velha_modo == "local" else "VOCÊ (X)  ×  GEMINI (O)"
        self.criar_rotulo(
            topo,
            modo,
            11,
            self.CORES["texto_secundario"],
            "bold",
        ).pack(side="right", pady=12)

        self.criar_rotulo(self.frame, "JOGO DA VELHA", 27, self.CORES["destaque"], "bold").pack(pady=(40, 10))
        if self.velha_fim_de_jogo:
            vencedor = verificar_vencedor(self.velha_tabuleiro)
            if vencedor is None:
                status = "Deu velha! A partida terminou empatada."
            elif self.velha_modo == "gemini":
                status = "Você venceu!" if vencedor == "X" else "O Gemini venceu."
            else:
                status = f"Vitória de {vencedor}!"
        elif self.velha_carregando:
            status = "Gemini está pensando..."
        else:
            status = self.velha_mensagem
        self.criar_rotulo(self.frame, status, 13, self.CORES["texto_secundario"]).pack(pady=(0, 24))

        tabuleiro = tk.Frame(self.frame, bg=self.CORES["painel"], padx=12, pady=12)
        tabuleiro.pack()
        for indice, valor in enumerate(self.velha_tabuleiro):
            ocupado = bool(valor)
            aguardar_ia = self.velha_modo == "gemini" and self.velha_turno == "O"
            estado = tk.DISABLED if ocupado or self.velha_fim_de_jogo or self.velha_carregando or aguardar_ia else tk.NORMAL
            cor = self.CORES["destaque"] if valor == "X" else "#f4c95d" if valor == "O" else self.CORES["painel_secundario"]
            cor_texto = self.CORES["fundo"] if ocupado else self.CORES["texto"]
            tk.Button(
                tabuleiro,
                text=valor or " ",
                command=lambda casa=indice: self.jogar_velha(casa),
                state=estado,
                bg=cor,
                fg=cor_texto,
                disabledforeground=self.CORES["fundo"] if ocupado else self.CORES["texto_secundario"],
                activebackground=self.CORES["destaque"],
                relief="flat",
                cursor="hand2",
                font=("Segoe UI", 30, "bold"),
                width=4,
                height=2,
            ).grid(row=indice // 3, column=indice % 3, padx=5, pady=5)

        if self.velha_mensagem.startswith("Não consegui") and not self.velha_fim_de_jogo:
            self.criar_botao(
                self.frame,
                "TENTAR GEMINI NOVAMENTE",
                self.solicitar_jogada_ia,
                principal=True,
            ).pack(pady=20)

        if self.velha_fim_de_jogo:
            botoes_finais = tk.Frame(self.frame, bg=self.CORES["fundo"])
            botoes_finais.pack(pady=22)
            self.criar_botao(
                botoes_finais,
                "JOGAR NOVAMENTE",
                lambda: self.iniciar_velha(self.velha_modo),
                principal=True,
            ).pack(side="left", padx=6)
            self.criar_botao(botoes_finais, "VOLTAR AOS JOGOS", self.mostrar_menu).pack(side="left", padx=6)

    def jogar_velha(self, indice):
        if (
            self.velha_fim_de_jogo
            or self.velha_carregando
            or self.velha_tabuleiro[indice]
            or (self.velha_modo == "gemini" and self.velha_turno == "O")
        ):
            return

        self.velha_tabuleiro[indice] = self.velha_turno
        if verificar_vencedor(self.velha_tabuleiro) or all(self.velha_tabuleiro):
            self.velha_fim_de_jogo = True
            self.mostrar_velha()
            return

        if self.velha_modo == "gemini":
            self.velha_turno = "O"
            self.velha_mensagem = "Gemini está pensando..."
            self.solicitar_jogada_ia()
            return

        self.velha_turno = "O" if self.velha_turno == "X" else "X"
        self.velha_mensagem = f"Vez de {self.velha_turno}."
        self.mostrar_velha()

    def solicitar_jogada_ia(self):
        if self.velha_modo != "gemini" or self.velha_turno != "O" or self.velha_carregando:
            return

        self.velha_carregando = True
        self.velha_mensagem = "Gemini está pensando..."
        self.mostrar_velha()
        partida_id = self.velha_partida_id
        tabuleiro = tuple(self.velha_tabuleiro)
        chave = self.api_key
        threading.Thread(
            target=self.consultar_jogada_ia,
            args=(partida_id, tabuleiro, chave),
            daemon=True,
        ).start()

    def consultar_jogada_ia(self, partida_id, tabuleiro, chave):
        try:
            indice = obter_jogada_gemini(tabuleiro, chave)
        except (errors.APIError, json.JSONDecodeError, KeyError, TypeError, RuntimeError, ValueError) as erro:
            self.root.after(0, lambda erro=erro: self.falha_jogada_ia(partida_id, erro))
        else:
            self.root.after(0, lambda: self.jogada_ia_concluida(partida_id, indice))

    def falha_jogada_ia(self, partida_id, erro=None):
        if partida_id != self.velha_partida_id:
            return
        self.velha_carregando = False
        self.velha_mensagem = "Não consegui obter a jogada. Verifique a chave e tente novamente."
        self.mostrar_velha()
        if erro is not None:
            messagebox.showerror(
                "Erro ao consultar o Gemini",
                f"{type(erro).__name__}: {erro}",
                parent=self.root,
            )

    def jogada_ia_concluida(self, partida_id, indice):
        if partida_id != self.velha_partida_id or self.velha_modo != "gemini":
            return
        if not isinstance(indice, int) or not 0 <= indice < len(self.velha_tabuleiro) or self.velha_tabuleiro[indice]:
            self.falha_jogada_ia(partida_id, ValueError("O Gemini retornou uma posição ocupada ou inválida."))
            return

        self.velha_carregando = False
        self.velha_tabuleiro[indice] = "O"
        if verificar_vencedor(self.velha_tabuleiro) or all(self.velha_tabuleiro):
            self.velha_fim_de_jogo = True
        else:
            self.velha_turno = "X"
            self.velha_mensagem = "Sua vez: jogue com X."
        self.mostrar_velha()

    def gerar_palavra(self, codigo):
        try:
            palavra, dica = obter_palavra_e_dica(codigo, self.api_key)
        except (errors.APIError, json.JSONDecodeError, KeyError, TypeError, RuntimeError, ValueError) as erro:
            self.root.after(0, lambda erro=erro: self.falha_ao_gerar(erro))
        else:
            self.root.after(0, lambda: self.palavra_gerada(palavra, dica))

    def falha_ao_gerar(self, erro):
        self.carregando = False
        self.api_key = None
        messagebox.showerror(
            "Não foi possível iniciar",
            f"Falha ao gerar a palavra. Verifique a chave da API e a conexão.\n\n{erro}",
            parent=self.root,
        )
        self.mostrar_dificuldades()

    def palavra_gerada(self, palavra, dica):
        self.palavra = palavra
        self.dica = dica
        self.letras_descobertas = ["_" if letra.isalpha() else letra for letra in palavra]
        self.carregando = False
        self.mensagem = "Clique em uma letra ou use o teclado."
        self.mostrar_partida()

    def desenhar_forca(self, canvas):
        cor = self.CORES["texto_secundario"]
        canvas.create_line(32, 215, 260, 215, fill=cor, width=5)
        canvas.create_line(78, 215, 78, 24, fill=cor, width=5)
        canvas.create_line(78, 24, 205, 24, fill=cor, width=5)
        canvas.create_line(205, 24, 205, 52, fill=cor, width=4)

        erros = self.tentativas_maximas - self.tentativas_restantes
        partes_visiveis = erros * 6 // self.tentativas_maximas
        tinta = self.CORES["erro"]
        if partes_visiveis >= 1:
            canvas.create_oval(183, 52, 227, 96, outline=tinta, width=4)
        if partes_visiveis >= 2:
            canvas.create_line(205, 96, 205, 153, fill=tinta, width=4)
        if partes_visiveis >= 3:
            canvas.create_line(205, 108, 174, 133, fill=tinta, width=4)
        if partes_visiveis >= 4:
            canvas.create_line(205, 108, 236, 133, fill=tinta, width=4)
        if partes_visiveis >= 5:
            canvas.create_line(205, 153, 177, 190, fill=tinta, width=4)
        if partes_visiveis >= 6:
            canvas.create_line(205, 153, 233, 190, fill=tinta, width=4)

    def mostrar_partida(self):
        self.teclado_ativo = not self.carregando and not self.fim_de_jogo
        self.limpar_janela()
        topo = tk.Frame(self.frame, bg=self.CORES["fundo"])
        topo.pack(fill="x")
        estado_menu = tk.DISABLED if self.carregando else tk.NORMAL
        self.criar_botao(topo, "MENU", self.mostrar_menu, state=estado_menu).pack(side="left")
        self.criar_rotulo(topo, f"DIFICULDADE: {self.dificuldade.upper()}", 11, self.CORES["texto_secundario"], "bold").pack(side="right", pady=12)

        if self.carregando:
            self.criar_rotulo(self.frame, "PREPARANDO SUA PARTIDA", 22, self.CORES["destaque"], "bold").pack(pady=(110, 12))
            self.criar_rotulo(self.frame, self.mensagem, 13, self.CORES["texto_secundario"]).pack()
            return

        area = tk.Frame(self.frame, bg=self.CORES["painel"], padx=20, pady=16)
        area.pack(fill="x", pady=(16, 12))
        canvas = tk.Canvas(area, width=290, height=235, bg=self.CORES["painel"], highlightthickness=0)
        canvas.pack(side="left", padx=(30, 45))
        self.desenhar_forca(canvas)

        info = tk.Frame(area, bg=self.CORES["painel"])
        info.pack(side="left", fill="both", expand=True, pady=28)
        self.criar_rotulo(info, "DICA", 10, self.CORES["destaque"], "bold", bg=self.CORES["painel"]).pack(anchor="w")
        self.criar_rotulo(info, self.dica, 14, self.CORES["texto"], bg=self.CORES["painel"], wraplength=360, justify="left").pack(anchor="w", pady=(5, 20))
        self.criar_rotulo(
            info,
            f"TENTATIVAS  {self.tentativas_restantes} / {self.tentativas_maximas}",
            14,
            self.CORES["texto"],
            "bold",
            bg=self.CORES["painel"],
        ).pack(anchor="w")
        self.criar_rotulo(info, self.mensagem, 10, self.CORES["texto_secundario"], bg=self.CORES["painel"], wraplength=360, justify="left").pack(anchor="w", pady=(14, 0))

        exibicao = self.palavra if self.fim_de_jogo and "_" in self.letras_descobertas else "".join(self.letras_descobertas)
        self.criar_rotulo(self.frame, "  ".join(exibicao), 25, self.CORES["texto"], "bold").pack(pady=(10, 14))

        teclado = tk.Frame(self.frame, bg=self.CORES["fundo"])
        teclado.pack(pady=4)
        for indice, letra in enumerate(self.ALFABETO):
            linha, coluna = divmod(indice, 7)
            if letra in self.letras_chutadas:
                cor = self.CORES["destaque"] if letra in self.palavra else self.CORES["erro"]
                botao = tk.Button(
                    teclado,
                    text=letra,
                    state=tk.DISABLED,
                    bg=cor,
                    disabledforeground=self.CORES["fundo"],
                    relief="flat",
                    font=("Segoe UI", 10, "bold"),
                    width=4,
                    pady=8,
                )
            else:
                botao = tk.Button(
                    teclado,
                    text=letra,
                    command=lambda escolha=letra: self.chutar_letra(escolha),
                    state=tk.DISABLED if self.fim_de_jogo else tk.NORMAL,
                    bg=self.CORES["painel_secundario"],
                    fg=self.CORES["texto"],
                    activebackground=self.CORES["destaque"],
                    relief="flat",
                    cursor="hand2",
                    font=("Segoe UI", 10, "bold"),
                    width=4,
                    pady=8,
                )
            botao.grid(row=linha, column=coluna, padx=3, pady=3)

        if self.fim_de_jogo:
            botoes_finais = tk.Frame(self.frame, bg=self.CORES["fundo"])
            botoes_finais.pack(pady=12)
            self.criar_botao(botoes_finais, "JOGAR NOVAMENTE", lambda: self.iniciar_partida(self.dificuldade), principal=True).pack(side="left", padx=6)
            self.criar_botao(botoes_finais, "MENU PRINCIPAL", self.mostrar_menu).pack(side="left", padx=6)

    def chutar_letra(self, letra):
        if not self.teclado_ativo or letra in self.letras_chutadas:
            return

        self.letras_chutadas.add(letra)
        if letra in self.palavra:
            for indice, caractere in enumerate(self.palavra):
                if caractere == letra:
                    self.letras_descobertas[indice] = letra
            self.mensagem = "Boa! Essa letra está na palavra."
        else:
            self.tentativas_restantes -= 1
            self.mensagem = "Essa letra não está na palavra."

        if "_" not in self.letras_descobertas:
            self.fim_de_jogo = True
            self.mensagem = f"Você venceu! A palavra era {self.palavra}."
        elif self.tentativas_restantes == 0:
            self.fim_de_jogo = True
            self.mensagem = f"Fim de jogo. A palavra era {self.palavra}."

        self.mostrar_partida()

    def on_key_press(self, event):
        letra = event.char.upper()
        if self.teclado_ativo and len(letra) == 1 and letra in self.ALFABETO:
            self.chutar_letra(letra)


def main():
    root = tk.Tk()
    JogoDaForcaApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
