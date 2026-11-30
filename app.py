import os
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

from conversoes import ErroConversao, converter, identificar, observacao, opcoes


FUNDO = "#141521"
PAINEL = "#1e2030"
CAMPO = "#282a40"
BORDA = "#3d405c"
TEXTO = "#f2f1fc"
SECUNDARIO = "#b6bad2"
DESTAQUE = "#ada1ff"
SUCESSO = "#8be1b9"
ERRO = "#ffa9b5"
FONTE = "Segoe UI"


def tamanho_amigavel(bytes_: int) -> str:
    tamanho = float(bytes_)
    for unidade in ("B", "KB", "MB", "GB", "TB"):
        if tamanho < 1024 or unidade == "TB":
            if unidade == "B":
                return f"{bytes_} B"
            return f"{tamanho:.1f}".replace(".", ",") + f" {unidade}"
        tamanho /= 1024


class Conversor:
    def __init__(self, janela):
        self.janela = janela
        self.entrada = None
        self.origem = None
        self.formatos = []
        self.destino = None
        self.resultado = None
        self.tarefa = None
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.recurso = Path(__file__).resolve().parent

        janela.title("Conversor de Arquivos")
        janela.minsize(580, 565)
        janela.geometry("690x610")
        janela.configure(bg=FUNDO)
        if (self.recurso / "conversor.ico").is_file():
            janela.iconbitmap(str(self.recurso / "conversor.ico"))
        janela.protocol("WM_DELETE_WINDOW", self.fechar)
        janela.bind("<Control-o>", lambda _evento: self.escolher_entrada())
        janela.bind("<Configure>", self.ajustar_texto)
        self.configurar_estilos()
        self.montar_interface()

    def configurar_estilos(self):
        estilo = ttk.Style(self.janela)
        estilo.theme_use("clam")
        estilo.configure("TButton", background=CAMPO, foreground=TEXTO, bordercolor=BORDA,
                         lightcolor=CAMPO, darkcolor=CAMPO, focuscolor=DESTAQUE,
                         font=(FONTE, 10, "bold"), padding=(13, 7))
        estilo.map("TButton", background=[("disabled", PAINEL), ("active", BORDA)],
                   foreground=[("disabled", "#777b97")])
        estilo.configure("Principal.TButton", background=DESTAQUE, foreground=FUNDO,
                         bordercolor=DESTAQUE, lightcolor=DESTAQUE, darkcolor=DESTAQUE,
                         focuscolor=FUNDO, font=(FONTE, 11, "bold"), padding=(22, 9))
        estilo.map("Principal.TButton", background=[("disabled", CAMPO), ("active", "#c7bfff")],
                   foreground=[("disabled", "#9094b0")])
        estilo.configure("TCombobox", background=CAMPO, fieldbackground=CAMPO,
                         bordercolor=BORDA, lightcolor=CAMPO, darkcolor=CAMPO,
                         foreground=TEXTO, arrowcolor=TEXTO, padding=7)
        estilo.map("TCombobox", fieldbackground=[("readonly", CAMPO), ("disabled", CAMPO)],
                   foreground=[("disabled", SECUNDARIO), ("readonly", TEXTO)],
                   selectbackground=[("readonly", CAMPO)], selectforeground=[("readonly", TEXTO)])
        self.janela.option_add("*TCombobox*Listbox.background", CAMPO)
        self.janela.option_add("*TCombobox*Listbox.foreground", TEXTO)
        self.janela.option_add("*TCombobox*Listbox.selectBackground", DESTAQUE)
        self.janela.option_add("*TCombobox*Listbox.selectForeground", FUNDO)
        self.janela.option_add("*TCombobox*Listbox.font", (FONTE, 11))
        estilo.configure("TProgressbar", background=DESTAQUE, troughcolor=CAMPO,
                         bordercolor=CAMPO, lightcolor=DESTAQUE, darkcolor=DESTAQUE, thickness=5)

    def montar_interface(self):
        cabecalho = tk.Frame(self.janela, bg=FUNDO)
        cabecalho.pack(fill="x", padx=28, pady=(24, 16))
        ttk.Button(cabecalho, text="Menu do Windows", command=self.gerenciar_menu).pack(side="right", anchor="n", pady=(5, 0))
        self.rotulo(cabecalho, "Conversor de Arquivos", 23, TEXTO, FUNDO, negrito=True).pack(anchor="w")
        self.rotulo(cabecalho, "Imagens, documentos, tabelas, áudio e vídeo", 10, SECUNDARIO, FUNDO).pack(anchor="w", pady=(4, 0))

        painel = tk.Frame(self.janela, bg=PAINEL, highlightbackground=BORDA, highlightthickness=1)
        painel.pack(fill="both", expand=True, padx=28)
        painel.columnconfigure(0, weight=1)

        self.rotulo(painel, "Arquivo de origem", 11, TEXTO, PAINEL, negrito=True).grid(row=0, column=0, sticky="w", padx=18, pady=(15, 7))
        drop = tk.Frame(painel, bg=CAMPO, highlightbackground=BORDA, highlightthickness=1, padx=13, pady=12)
        drop.grid(row=1, column=0, sticky="ew", padx=18)
        drop.columnconfigure(0, weight=1, minsize=240)
        self.botao_entrada = ttk.Button(drop, text="Escolher arquivo", command=self.escolher_entrada)
        self.botao_entrada.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))
        self.nome = self.rotulo(drop, "Arraste um arquivo até aqui", 11, TEXTO, CAMPO, negrito=True)
        self.nome.grid(row=0, column=0, sticky="ew")
        self.info = self.rotulo(drop, "Ou selecione no seu computador", 9, SECUNDARIO, CAMPO)
        self.info.grid(row=1, column=0, sticky="ew", pady=(3, 0))
        for widget in (drop, self.nome, self.info):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self.receber_arquivo)

        self.rotulo(painel, "Converter para", 11, TEXTO, PAINEL, negrito=True).grid(row=2, column=0, sticky="w", padx=18, pady=(15, 7))
        formatos = tk.Frame(painel, bg=PAINEL)
        formatos.grid(row=3, column=0, sticky="ew", padx=18)
        formatos.columnconfigure(0, weight=1)
        self.combo = ttk.Combobox(formatos, state="disabled", font=(FONTE, 11))
        self.combo.set("Escolha um arquivo para ver os formatos")
        self.combo.grid(row=0, column=0, sticky="ew")
        self.combo.bind("<<ComboboxSelected>>", self.alterar_formato)

        self.seletor_pagina = tk.Frame(formatos, bg=PAINEL)
        self.seletor_pagina.grid(row=0, column=1, padx=(12, 0), sticky="e")
        self.rotulo(self.seletor_pagina, "Página", 10, TEXTO, PAINEL).pack(side="left", padx=(0, 7))
        self.pagina = tk.StringVar(value="1")
        self.campo_pagina = ttk.Spinbox(self.seletor_pagina, from_=1, to=99999, width=6, textvariable=self.pagina, font=(FONTE, 10))
        self.campo_pagina.pack(side="left")
        self.seletor_pagina.grid_remove()

        self.nota = self.rotulo(painel, "", 9, SECUNDARIO, PAINEL)
        self.nota.grid(row=4, column=0, sticky="ew", padx=18, pady=(5, 0))

        self.rotulo(painel, "Salvar em", 11, TEXTO, PAINEL, negrito=True).grid(row=5, column=0, sticky="w", padx=18, pady=(13, 7))
        salvar = tk.Frame(painel, bg=PAINEL)
        salvar.grid(row=6, column=0, sticky="ew", padx=18, pady=(0, 14))
        salvar.columnconfigure(0, weight=1, minsize=200)
        self.local = self.rotulo(salvar, "A saída será salva ao lado do original", 10, SECUNDARIO, CAMPO)
        self.local.configure(padx=10, pady=7, highlightthickness=1, highlightbackground=BORDA)
        self.local.grid(row=0, column=0, sticky="ew")
        self.botao_destino = ttk.Button(salvar, text="Alterar…", command=self.escolher_destino, state="disabled")
        self.botao_destino.grid(row=0, column=1, padx=(9, 0), sticky="e")

        rodape = tk.Frame(self.janela, bg=FUNDO)
        rodape.pack(fill="x", padx=28, pady=(14, 17))
        rodape.columnconfigure(0, weight=1)
        self.progresso = ttk.Progressbar(rodape, mode="indeterminate")
        self.progresso.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 9))
        self.progresso.grid_remove()
        self.status = self.rotulo(rodape, "Seus arquivos ficam no computador.", 10, SECUNDARIO, FUNDO)
        self.status.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        self.botao_resultado = ttk.Button(rodape, text="Abrir pasta", command=self.abrir_pasta)
        self.botao_resultado.grid(row=1, column=1, padx=(0, 9))
        self.botao_resultado.grid_remove()
        self.botao_converter = ttk.Button(rodape, text="Converter", command=self.iniciar_conversao,
                                          style="Principal.TButton", state="disabled")
        self.botao_converter.grid(row=1, column=2, sticky="e")

    @staticmethod
    def rotulo(pai, texto, pontos, cor, fundo, negrito=False):
        return tk.Label(pai, text=texto, fg=cor, bg=fundo, anchor="w", justify="left",
                        font=(FONTE, pontos, "bold" if negrito else "normal"))

    def ajustar_texto(self, evento):
        if evento.widget is self.janela and hasattr(self, "nota"):
            self.nota.configure(wraplength=max(340, evento.width - 98))
            self.status.configure(wraplength=max(230, evento.width - 310))
            if self.entrada:
                self.atualizar_caminhos(evento.width)

    @staticmethod
    def abreviar(texto, limite):
        if len(texto) <= limite:
            return texto
        meio = limite // 2
        return f"{texto[:meio]}…{texto[-meio:]}"

    def atualizar_caminhos(self, largura):
        self.nome.configure(text=self.abreviar(self.entrada.name, max(31, (largura - 252) // 8)))
        if self.destino:
            self.local.configure(text=self.abreviar(str(self.destino), max(35, (largura - 214) // 7)))

    def escolher_entrada(self):
        if self.tarefa:
            return
        caminho = filedialog.askopenfilename(parent=self.janela, title="Escolher arquivo", filetypes=[("Todos os arquivos", "*")])
        if caminho:
            self.carregar(Path(caminho))

    def receber_arquivo(self, evento):
        if not self.tarefa:
            arquivos = self.janela.tk.splitlist(evento.data)
            if len(arquivos) == 1:
                self.carregar(Path(arquivos[0]))
            else:
                self.status.configure(text="Arraste um arquivo por vez.", fg=ERRO)
        return evento.action

    def carregar(self, caminho):
        try:
            caminho = caminho.absolute()
            if not caminho.is_file():
                raise ErroConversao("Escolha um arquivo que exista no computador.")
            tamanho = caminho.stat().st_size
            origem = identificar(caminho)
        except (OSError, ErroConversao) as erro:
            self.status.configure(text=str(erro), fg=ERRO)
            return

        self.entrada = caminho
        self.origem = origem
        self.formatos = opcoes(origem)
        self.info.configure(text=f"{origem.grupo}   ·   {tamanho_amigavel(tamanho)}")
        self.pagina.set("1")
        self.combo.configure(values=[formato.rotulo for formato in self.formatos], state="readonly")
        self.combo.current(0)
        self.botao_destino.configure(state="normal")
        self.botao_converter.configure(state="normal")
        self.alterar_formato()

    def alterar_formato(self, _evento=None):
        formato = self.formatos[self.combo.current()]
        sufixo = "-paginas" if formato.codigo == "pdf_pngs" else ""
        base = self.entrada.name[:-len(self.origem.sufixo)] if self.origem.sufixo else self.entrada.name
        pasta = self.entrada.parent
        self.destino = pasta / f"{base}{sufixo}{formato.extensao}"
        numero = 2
        while self.destino.exists():
            self.destino = pasta / f"{base}{sufixo} ({numero}){formato.extensao}"
            numero += 1

        if self.origem.grupo == "PDF" and formato.codigo in {"png", "jpg"}:
            self.seletor_pagina.grid()
        else:
            self.seletor_pagina.grid_remove()
        self.nota.configure(text=observacao(self.origem, formato))
        self.resultado = None
        self.status.configure(text="Pronto para converter.", fg=SECUNDARIO)
        self.botao_resultado.grid_remove()
        self.atualizar_caminhos(self.janela.winfo_width())

    def escolher_destino(self):
        formato = self.formatos[self.combo.current()]
        caminho = filedialog.asksaveasfilename(parent=self.janela, title="Salvar arquivo convertido",
                                               initialdir=str(self.destino.parent), initialfile=self.destino.name,
                                               defaultextension=formato.extensao, filetypes=[(formato.rotulo, f"*{formato.extensao}")],
                                               confirmoverwrite=False)
        if caminho:
            destino = Path(caminho)
            if not destino.name.lower().endswith(formato.extensao):
                messagebox.showerror("Extensão inválida", f"O nome precisa terminar em {formato.extensao}.", parent=self.janela)
                return
            self.destino = destino
            self.atualizar_caminhos(self.janela.winfo_width())

    def iniciar_conversao(self):
        if not self.entrada or self.tarefa:
            return
        formato = self.formatos[self.combo.current()]
        pagina = 1
        if self.seletor_pagina.winfo_ismapped():
            try:
                pagina = int(self.pagina.get())
                if pagina < 1:
                    raise ValueError
            except ValueError:
                self.status.configure(text="Digite o número da página do PDF.", fg=ERRO)
                self.campo_pagina.focus_set()
                return
        destino = self.destino
        substituir = destino.exists()
        if substituir and not messagebox.askyesno("Substituir arquivo?", f"Já existe um arquivo com este nome.\n\n{destino.name}\n\nSubstituir?", parent=self.janela):
            return
        self.botao_resultado.grid_remove()
        self.status.configure(text="Convertendo…", fg=DESTAQUE)
        self.bloquear(True)
        self.progresso.grid()
        self.progresso.start(11)
        self.tarefa = self.executor.submit(converter, self.entrada, destino, self.origem, formato, pagina, substituir)
        self.janela.after(100, self.verificar_conversao)

    def bloquear(self, bloqueado):
        estado = "disabled" if bloqueado else "normal"
        for controle in (self.botao_entrada, self.botao_destino, self.botao_converter, self.campo_pagina):
            controle.configure(state=estado)
        self.combo.configure(state="disabled" if bloqueado else "readonly")

    def verificar_conversao(self):
        if not self.tarefa.done():
            self.janela.after(100, self.verificar_conversao)
            return
        self.progresso.stop()
        self.progresso.grid_remove()
        self.bloquear(False)
        try:
            self.tarefa.result()
        except Exception as erro:
            texto = str(erro) or type(erro).__name__
            if isinstance(erro, FileExistsError):
                texto = "Já existe um arquivo no destino. Escolha outro nome ou tente substituir."
            self.status.configure(text="A conversão falhou.", fg=ERRO)
            messagebox.showerror("Erro na conversão", texto, parent=self.janela)
        else:
            self.resultado = self.destino
            self.status.configure(text="Arquivo convertido e salvo.", fg=SUCESSO)
            self.botao_resultado.grid()
        finally:
            self.tarefa = None

    def abrir_pasta(self):
        try:
            os.startfile(self.resultado.parent)
        except OSError as erro:
            messagebox.showerror("Erro ao abrir a pasta", str(erro), parent=self.janela)

    def gerenciar_menu(self):
        import explorador

        if not getattr(sys, "frozen", False):
            messagebox.showinfo("Menu do Windows", "Abra a versão .exe do Conversor de Arquivos para configurar o menu.", parent=self.janela)
            return
        try:
            executavel = Path(sys.executable)
            if explorador.esta_registrado(executavel):
                if messagebox.askyesno("Menu do Windows", "A opção Converter arquivo… já está disponível. Remover do menu?", parent=self.janela):
                    explorador.remover()
                    messagebox.showinfo("Menu do Windows", "Opção removida.", parent=self.janela)
            elif messagebox.askyesno("Menu do Windows", "Adicionar Converter arquivo… ao menu de clique direito do Explorador?", parent=self.janela):
                explorador.registrar(executavel)
                messagebox.showinfo("Menu do Windows", "Opção adicionada. No Windows 11, procure também em Mostrar mais opções.", parent=self.janela)
        except OSError as erro:
            messagebox.showerror("Erro no menu do Windows", str(erro), parent=self.janela)

    def fechar(self):
        if self.tarefa:
            self.status.configure(text="Aguarde a conversão terminar.", fg=DESTAQUE)
            return
        self.executor.shutdown(wait=False)
        self.janela.destroy()


def main():
    janela = TkinterDnD.Tk()
    app = Conversor(janela)
    if len(sys.argv) > 1:
        janela.after(0, app.carregar, Path(sys.argv[1]))
    janela.mainloop()


if __name__ == "__main__":
    main()
