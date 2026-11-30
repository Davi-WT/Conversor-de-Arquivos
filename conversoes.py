import codecs
import csv
import io
import json
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import warnings
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import date, time, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

from PIL import Image, ImageOps, ImageSequence


class ErroConversao(Exception):
    pass


@dataclass(frozen=True)
class Formato:
    codigo: str
    extensao: str
    rotulo: str


FORMATOS = {
    codigo: Formato(codigo, f".{codigo}", f"{rotulo}  (.{codigo})")
    for codigo, rotulo in {
        "png": "Imagem PNG", "jpg": "Imagem JPEG", "webp": "Imagem WebP",
        "avif": "Imagem AVIF", "gif": "Imagem GIF", "bmp": "Imagem BMP",
        "tiff": "Imagem TIFF", "ico": "Ícone do Windows", "pdf": "Documento PDF",
        "txt": "Texto simples", "html": "Página HTML", "docx": "Documento Word",
        "csv": "Tabela CSV", "tsv": "Tabela TSV", "json": "Dados JSON",
        "xlsx": "Planilha Excel", "mp3": "Áudio MP3", "wav": "Áudio WAV",
        "m4a": "Áudio M4A", "flac": "Áudio FLAC", "ogg": "Áudio Ogg Vorbis",
        "opus": "Áudio Opus", "mp4": "Vídeo MP4", "webm": "Vídeo WebM",
        "mkv": "Vídeo MKV", "mov": "Vídeo MOV", "avi": "Vídeo AVI",
        "zip": "Compactado ZIP", "tar.gz": "Compactado TAR.GZ",
    }.items()
}
FORMATOS["pdf_pngs"] = Formato("pdf_pngs", ".zip", "Todas as páginas em PNG  (.zip)")

IMAGEM = {
    "PNG": "png", "JPEG": "jpg", "WEBP": "webp", "AVIF": "avif", "GIF": "gif",
    "BMP": "bmp", "TIFF": "tiff", "ICO": "ico",
}
SAIDAS_IMAGEM = ("png", "jpg", "webp", "avif", "gif", "bmp", "tiff", "ico", "pdf")
SAIDAS_TEXTO = ("txt", "html", "docx", "pdf")
SAIDAS_TABELA = ("csv", "tsv", "json", "xlsx")
SAIDAS_AUDIO = ("mp3", "wav", "m4a", "flac", "ogg", "opus")
SAIDAS_VIDEO = ("mp4", "webm", "mkv", "mov", "avi")
ENTRADAS_AUDIO = {*SAIDAS_AUDIO, "aac", "aif", "aiff", "alac", "amr", "oga", "wma"}
ENTRADAS_VIDEO = {*SAIDAS_VIDEO, "3gp", "asf", "flv", "m2ts", "m4v", "mpeg", "mpg", "mts", "ogv", "ts", "vob", "wmv"}
ENTRADAS_TEXTO = {"txt", "md", "markdown", "docx", "html", "htm", "log"}
ENTRADAS_TABELA = {*SAIDAS_TABELA, "xlsm"}
ENTRADAS_COMPACTADO = {"zip", "tar", "tar.gz", "tgz"}
EXTENSOES_CONHECIDAS = {
    *SAIDAS_IMAGEM, "jpeg", "jfif", "tif", "pcx", "ppm", "pgm", "pbm", "tga", "dds", "psd",
    *ENTRADAS_AUDIO, *ENTRADAS_VIDEO, *ENTRADAS_TEXTO, *ENTRADAS_TABELA,
    "zip", "tar", "gz", "tgz",
}


@dataclass(frozen=True)
class Origem:
    grupo: str
    codigo: str
    sufixo: str


def identificar(caminho: Path) -> Origem:
    sufixo = ".tar.gz" if caminho.name.lower().endswith(".tar.gz") else caminho.suffix.lower()
    codigo = sufixo.removeprefix(".")

    with caminho.open("rb") as arquivo:
        if arquivo.read(1024).lstrip().startswith(b"%PDF-"):
            return Origem("PDF", "pdf", sufixo)

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(caminho) as imagem:
                return Origem("Imagem", IMAGEM.get(imagem.format, codigo), sufixo)
    except (OSError, SyntaxError):
        pass
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        return Origem("Imagem", {"jpeg": "jpg", "tif": "tiff"}.get(codigo, codigo), sufixo)

    if codigo == "pdf":
        return Origem("PDF", codigo, sufixo)
    if codigo in ENTRADAS_AUDIO:
        return Origem("Áudio", {"oga": "ogg"}.get(codigo, codigo), sufixo)
    if codigo in ENTRADAS_VIDEO:
        return Origem("Vídeo", codigo, sufixo)
    if codigo in ENTRADAS_TEXTO:
        return Origem("Documento", {"htm": "html", "markdown": "md"}.get(codigo, codigo), sufixo)
    if codigo in ENTRADAS_TABELA:
        return Origem("Tabela", codigo, sufixo)
    if codigo in ENTRADAS_COMPACTADO:
        return Origem("Compactado", {"tgz": "tar.gz"}.get(codigo, codigo), sufixo)
    return Origem("Arquivo", codigo, sufixo)


def opcoes(origem: Origem) -> list[Formato]:
    saidas = {
        "Imagem": SAIDAS_IMAGEM,
        "PDF": ("png", "jpg", "pdf_pngs", "txt", "docx"),
        "Documento": SAIDAS_TEXTO,
        "Tabela": SAIDAS_TABELA,
        "Áudio": SAIDAS_AUDIO,
        "Vídeo": (*SAIDAS_VIDEO, *SAIDAS_AUDIO),
    }.get(origem.grupo, ())
    return [FORMATOS[codigo] for codigo in (*saidas, "zip", "tar.gz") if codigo != origem.codigo]


def observacao(origem: Origem, formato: Formato) -> str:
    codigo = formato.codigo
    if codigo in {"zip", "tar.gz"}:
        if origem.grupo == "Compactado":
            return "Os arquivos do pacote serão recompactados no formato escolhido."
        return "O arquivo será incluído inteiro dentro do pacote compactado."
    if origem.grupo == "PDF":
        if codigo in {"png", "jpg"}:
            return "Escolha a página do PDF que você quer transformar em imagem."
        if codigo == "pdf_pngs":
            return "Cada página vira uma imagem PNG dentro do ZIP."
        return "Extrai o texto selecionável do PDF. Páginas digitalizadas podem virar imagens."
    if origem.grupo == "Imagem":
        if codigo in {"pdf", "tiff"}:
            return "Se a imagem tiver vários quadros, cada um vira uma página."
        if codigo in {"gif", "webp", "avif"}:
            return "O formato aceita animações. Quadros animados são exportados juntos."
        return "De uma imagem animada ou com várias páginas, será usado o primeiro quadro."
    if origem.grupo == "Documento":
        if origem.codigo == "md" and codigo == "html":
            return "Converte títulos, listas e outras marcações Markdown em uma página HTML."
        return "Converte o conteúdo em texto. O layout e as imagens do original ficam de fora."
    if origem.grupo == "Tabela":
        if origem.codigo in {"xlsx", "xlsm"}:
            return "Usa a primeira aba com os valores salvos na planilha."
        if origem.codigo == "json":
            return "Use um array JSON de objetos, com um objeto para cada linha da tabela."
        return "A primeira linha é usada como cabeçalho na conversão para JSON."
    if origem.grupo == "Vídeo" and codigo in SAIDAS_AUDIO:
        return "Extrai a primeira faixa de áudio do vídeo."
    return "Usa a primeira faixa de cada tipo compatível com o formato escolhido."


def converter(entrada: Path, destino: Path, origem: Origem, formato: Formato, pagina=1, substituir=False):
    if formato not in opcoes(origem) or not destino.name.lower().endswith(formato.extensao):
        raise ErroConversao("Escolha um formato compatível e mantenha a extensão no nome da saída.")
    if entrada.resolve() == destino.resolve() or (destino.exists() and entrada.samefile(destino)):
        raise ErroConversao("Escolha um nome diferente para preservar o arquivo original.")

    with tempfile.TemporaryDirectory(prefix=".conversor-", dir=destino.parent) as pasta:
        temporario = Path(pasta, f"saida{formato.extensao}")
        codigo = formato.codigo
        if codigo in {"zip", "tar.gz"}:
            compactar(entrada, temporario, origem, codigo)
        elif origem.grupo == "Imagem":
            converter_imagem(entrada, temporario, codigo)
        elif origem.grupo == "PDF":
            converter_pdf(entrada, temporario, codigo, pagina)
        elif origem.grupo == "Documento":
            converter_documento(entrada, temporario, origem.codigo, codigo)
        elif origem.grupo == "Tabela":
            converter_tabela(entrada, temporario, origem.codigo, codigo)
        else:
            converter_midia(entrada, temporario, codigo)

        if substituir:
            temporario.replace(destino)
        elif os.name == "nt":
            temporario.rename(destino)
        else:
            os.link(temporario, destino)


def compactar(entrada: Path, destino: Path, origem: Origem, formato: str):
    if origem.grupo != "Compactado":
        if formato == "zip":
            with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as pacote:
                pacote.write(entrada, entrada.name)
        else:
            with tarfile.open(destino, "w:gz") as pacote:
                pacote.add(entrada.resolve(), arcname=entrada.name)
        return

    if formato == "tar.gz":
        with zipfile.ZipFile(entrada) as origem_zip, tarfile.open(destino, "w:gz") as pacote:
            for membro in origem_zip.infolist():
                modo = stat.S_IFMT(membro.external_attr >> 16)
                if modo not in {0, stat.S_IFDIR, stat.S_IFREG}:
                    raise ErroConversao("O ZIP contém links ou entradas especiais.")
                nome = nome_interno(membro.filename, membro.is_dir())
                if nome is None:
                    continue
                registro = tarfile.TarInfo(nome)
                if membro.is_dir():
                    registro.type = tarfile.DIRTYPE
                    registro.mode = 0o755
                    pacote.addfile(registro)
                else:
                    registro.size = membro.file_size
                    with origem_zip.open(membro) as dados:
                        pacote.addfile(registro, dados)
    else:
        with tarfile.open(entrada, "r|*", stream=True) as origem_tar, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as pacote:
            for membro in origem_tar:
                if not (membro.isfile() or membro.isdir()):
                    raise ErroConversao("O TAR contém links ou entradas especiais.")
                nome = nome_interno(membro.name, membro.isdir())
                if nome is None:
                    continue
                if membro.isdir():
                    pacote.mkdir(nome)
                else:
                    with origem_tar.extractfile(membro) as dados, pacote.open(nome, "w", force_zip64=True) as novo:
                        shutil.copyfileobj(dados, novo)


def nome_interno(nome: str, diretorio: bool) -> str | None:
    caminho = PurePosixPath(nome.replace("\\", "/"))
    if caminho.is_absolute() or any(parte == ".." or ":" in parte for parte in caminho.parts):
        raise ErroConversao("O pacote contém um caminho inválido.")
    if diretorio and not caminho.parts:
        return None
    if not caminho.parts:
        raise ErroConversao("O pacote contém um arquivo sem nome.")
    return caminho.as_posix()


def converter_imagem(entrada: Path, destino: Path, codigo: str):
    formatos_multiplos = {"gif", "webp", "avif", "tiff", "pdf"}
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(entrada) as imagem:
            duracoes = []
            quadros = []
            for quadro in ImageSequence.Iterator(imagem):
                duracoes.append(quadro.info.get("duration") or 100)
                quadro = ImageOps.exif_transpose(quadro)
                if codigo in {"jpg", "bmp", "pdf"}:
                    transparente = quadro.convert("RGBA")
                    quadro = Image.new("RGB", transparente.size, "white")
                    quadro.paste(transparente, mask=transparente.getchannel("A"))
                elif quadro.mode not in {"1", "L", "LA", "RGB", "RGBA", "I;16"} or codigo in {"gif", "webp", "avif", "ico"}:
                    quadro = quadro.convert("RGBA")
                if codigo == "ico":
                    quadro.thumbnail((256, 256), Image.Resampling.LANCZOS)
                    lado = next(tamanho for tamanho in (16, 24, 32, 48, 64, 128, 256) if tamanho >= max(quadro.size))
                    quadrado = Image.new("RGBA", (lado, lado))
                    quadrado.paste(quadro, ((lado - quadro.width) // 2, (lado - quadro.height) // 2))
                    quadro = quadrado
                quadros.append(quadro)
                if codigo not in formatos_multiplos:
                    break

            parametros = {}
            if codigo in {"jpg", "webp", "avif"}:
                parametros["quality"] = 90
            if len(quadros) > 1:
                parametros.update(save_all=True, append_images=quadros[1:])
                if codigo in {"gif", "webp", "avif"}:
                    parametros.update(duration=duracoes, loop=imagem.info.get("loop", 0))
            nome_formato = "PDF" if codigo == "pdf" else next(nome for nome, valor in IMAGEM.items() if valor == codigo)
            quadros[0].save(destino, nome_formato, **parametros)


def converter_pdf(entrada: Path, destino: Path, codigo: str, numero: int):
    from pypdfium2 import PdfDocument

    with PdfDocument(entrada) as pdf:
        if codigo in {"txt", "docx"}:
            textos = []
            for indice in range(len(pdf)):
                with closing(pdf[indice]) as pagina, closing(pagina.get_textpage()) as texto:
                    linha = texto.get_text_bounded().strip()
                    if linha:
                        textos.append(linha)
            if not textos:
                raise ErroConversao("O PDF não tem texto selecionável. Tente converter as páginas em imagens.")
            salvar_texto("\n\n".join(textos), destino, codigo)
        elif codigo == "pdf_pngs":
            with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as pacote:
                for indice in range(len(pdf)):
                    with closing(pdf[indice]) as pagina, closing(pagina.render(scale=2)) as bitmap, io.BytesIO() as dados:
                        bitmap.to_pil().save(dados, "PNG")
                        pacote.writestr(f"pagina-{indice + 1:04}.png", dados.getbuffer())
        else:
            if not 1 <= numero <= len(pdf):
                raise ErroConversao(f"Escolha uma página de 1 a {len(pdf)}.")
            with closing(pdf[numero - 1]) as pagina, closing(pagina.render(scale=2)) as bitmap:
                imagem = bitmap.to_pil()
                if codigo == "jpg":
                    imagem.convert("RGB").save(destino, "JPEG", quality=90)
                else:
                    imagem.save(destino, "PNG")


def ler_texto(entrada: Path) -> str:
    dados = entrada.read_bytes()
    if dados.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return dados.decode("utf-32")
    if dados.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return dados.decode("utf-16")
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252")


class TextoHTML(HTMLParser):
    blocos = {"address", "article", "blockquote", "br", "div", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "li", "p", "pre", "section", "tr"}
    ocultos = {"head", "script", "style", "template"}

    def __init__(self):
        super().__init__()
        self.partes = []
        self.oculto = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.ocultos:
            self.oculto += 1
        elif tag in self.blocos and not self.oculto:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in self.ocultos and self.oculto:
            self.oculto -= 1
        elif tag in {"td", "th"} and not self.oculto:
            self.partes.append("\t")

    def handle_data(self, data):
        if not self.oculto:
            self.partes.append(data)


def converter_documento(entrada: Path, destino: Path, origem: str, codigo: str):
    if origem == "docx":
        from docx import Document
        from docx.table import Table

        partes = []
        for item in Document(entrada).iter_inner_content():
            if isinstance(item, Table):
                partes.extend("\t".join(celula.text for celula in linha.cells) for linha in item.rows)
            else:
                partes.append(item.text)
        texto = "\n".join(partes)
    else:
        texto = ler_texto(entrada)
        if origem == "md":
            from markdown import markdown
            from nh3 import clean

            html = clean(markdown(texto, extensions=["tables", "fenced_code"]),
                         clean_content_tags={"script", "style", "template"},
                         tags=TextoHTML.blocos | {"a", "b", "code", "em", "hr", "i", "ol", "strong", "table", "tbody", "td", "th", "thead", "ul"},
                         attributes={"a": {"href", "title"}}, url_schemes={"http", "https", "mailto"})
            if codigo == "html":
                salvar_html(html, destino)
                return
            texto = html
        if origem in {"html", "md"}:
            parser = TextoHTML()
            parser.feed(texto)
            parser.close()
            texto = "".join(parser.partes).strip()

    salvar_texto(texto, destino, codigo)


def salvar_html(corpo: str, destino: Path):
    destino.write_text(
        '<!doctype html>\n<html lang="pt-BR">\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>Documento convertido</title>\n'
        '<style>body{font:1rem/1.6 system-ui;margin:2rem auto;padding:0 1rem;max-width:70ch}'
        'pre{white-space:pre-wrap;overflow-wrap:anywhere}td,th{padding:.25rem .6rem;border:1px solid #888}'
        'table{border-collapse:collapse}</style>\n'
        f'<body>\n{corpo}\n</body>\n</html>\n', encoding="utf-8")


def salvar_texto(texto: str, destino: Path, codigo: str):
    if codigo == "txt":
        destino.write_text(texto, encoding="utf-8", newline="\n")
    elif codigo == "html":
        salvar_html(f"<pre>{escape(texto)}</pre>", destino)
    elif codigo == "docx":
        from docx import Document

        documento = Document()
        for linha in texto.splitlines():
            documento.add_paragraph(linha)
        documento.save(destino)
    else:
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        pasta_fontes = Path(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        fonte = "Helvetica"
        if (pasta_fontes / "arial.ttf").is_file():
            fonte = "ConversorArial"
            pdfmetrics.registerFont(TTFont(fonte, str(pasta_fontes / "arial.ttf")))
        estilo = ParagraphStyle("Texto", fontName=fonte, fontSize=11, leading=16)
        paragrafos = [Paragraph(escape(linha.expandtabs(4)), estilo) if linha.strip() else Spacer(1, 16)
                      for linha in texto.splitlines()]
        SimpleDocTemplate(str(destino)).build(paragrafos or [Spacer(1, 16)])


def ler_tabela(entrada: Path, origem: str) -> list[list]:
    if origem in {"xlsx", "xlsm"}:
        from openpyxl import load_workbook

        planilha = load_workbook(entrada, read_only=True, data_only=True)
        try:
            return [list(linha) for linha in planilha.worksheets[0].values]
        finally:
            planilha.close()
    if origem == "json":
        registros = json.loads(ler_texto(entrada))
        if not isinstance(registros, list) or not registros or not all(isinstance(item, dict) for item in registros):
            raise ErroConversao("O JSON precisa conter um array de objetos com os dados da tabela.")
        colunas = list(dict.fromkeys(chave for item in registros for chave in item))
        if not colunas:
            raise ErroConversao("O JSON precisa ter pelo menos uma coluna.")
        return [colunas, *[[item.get(chave) for chave in colunas] for item in registros]]

    texto = ler_texto(entrada)
    separador = "\t" if origem == "tsv" else ","
    if origem == "csv" and texto.strip():
        try:
            separador = csv.Sniffer().sniff(texto[:8192], delimiters=",;\t").delimiter
        except csv.Error:
            pass
    return list(csv.reader(io.StringIO(texto, newline=""), delimiter=separador, strict=True))


def valor_json(valor):
    if isinstance(valor, (date, time)):
        return valor.isoformat()
    if isinstance(valor, timedelta):
        return str(valor)
    return valor


def valor_tabela(valor):
    if isinstance(valor, (list, dict)):
        return json.dumps(valor, ensure_ascii=False)
    return valor


def converter_tabela(entrada: Path, destino: Path, origem: str, codigo: str):
    linhas = ler_tabela(entrada, origem)
    if not linhas:
        raise ErroConversao("A tabela está vazia.")
    if codigo == "json":
        cabecalho = [str(nome).strip() if nome is not None else "" for nome in linhas[0]]
        while cabecalho and not cabecalho[-1] and all(len(linha) < len(cabecalho) or linha[len(cabecalho) - 1] in {None, ""} for linha in linhas[1:]):
            cabecalho.pop()
        if not cabecalho or not all(cabecalho) or len(set(cabecalho)) != len(cabecalho):
            raise ErroConversao("Preencha o cabeçalho com um nome diferente para cada coluna.")
        registros = []
        for numero, linha in enumerate(linhas[1:], 2):
            if any(valor not in {None, ""} for valor in linha[len(cabecalho):]):
                raise ErroConversao(f"Há valores sem coluna no cabeçalho na linha {numero}.")
            if linha:
                registros.append({nome: valor_json(linha[indice]) if indice < len(linha) else None
                                  for indice, nome in enumerate(cabecalho)})
        destino.write_text(json.dumps(registros, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    elif codigo == "xlsx":
        from openpyxl import Workbook
        from openpyxl.cell import WriteOnlyCell

        if len(linhas) > 1_048_576 or max(map(len, linhas)) > 16_384:
            raise ErroConversao("A tabela excede o número de linhas ou colunas de uma planilha Excel.")
        planilha = Workbook(write_only=True)
        aba = planilha.create_sheet("Dados")
        try:
            for linha in linhas:
                celulas = []
                for valor in map(valor_tabela, linha):
                    if isinstance(valor, str):
                        if len(valor) > 32767:
                            raise ErroConversao("Uma célula excede o limite de 32.767 caracteres do Excel.")
                        celula = WriteOnlyCell(aba, value=valor)
                        celula.data_type = "s"
                        valor = celula
                    celulas.append(valor)
                aba.append(celulas)
            planilha.save(destino)
        finally:
            if not aba.closed:
                aba.close()
            planilha.close()
    else:
        with destino.open("w", encoding="utf-8-sig", newline="") as arquivo:
            csv.writer(arquivo, delimiter="\t" if codigo == "tsv" else ",").writerows(
                [valor_tabela(valor) for valor in linha] for linha in linhas)


def converter_midia(entrada: Path, destino: Path, codigo: str):
    from imageio_ffmpeg import get_ffmpeg_exe

    audio = {
        "mp3": ["-c:a", "libmp3lame", "-q:a", "2"], "wav": ["-c:a", "pcm_s16le"],
        "m4a": ["-c:a", "aac", "-b:a", "192k"], "flac": ["-c:a", "flac"],
        "ogg": ["-c:a", "libvorbis", "-q:a", "5"], "opus": ["-c:a", "libopus", "-b:a", "128k"],
    }
    h264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k"]
    video = {
        "mp4": [*h264, "-movflags", "+faststart"], "mov": [*h264, "-movflags", "+faststart"], "mkv": h264,
        "webm": ["-c:v", "libvpx-vp9", "-crf", "31", "-b:v", "0", "-c:a", "libopus"],
        "avi": ["-c:v", "mpeg4", "-q:v", "4", "-c:a", "libmp3lame", "-q:a", "3"],
    }
    if codigo in audio:
        canais = ["-ac", "2"] if codigo in {"mp3", "ogg"} else []
        parametros = ["-map", "0:a:0", *canais, *audio[codigo]]
    else:
        parametros = ["-map", "0:V:0", "-map", "0:a:0?", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                      "-pix_fmt", "yuv420p", *video[codigo]]
    processo = subprocess.run(
        [get_ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file,pipe",
         "-i", str(entrada.resolve()), *parametros, "-y", str(destino.resolve())],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if processo.returncode:
        if "matches no streams" in processo.stderr and codigo in audio:
            raise ErroConversao("O arquivo escolhido não tem uma faixa de áudio.")
        detalhes = processo.stderr.strip()[-900:]
        raise ErroConversao(f"O FFmpeg não conseguiu converter esse arquivo.\n{detalhes}")
