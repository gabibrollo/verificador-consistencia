"""Extrai o texto de arquivos TXT, DOCX e PDF."""

import io
import zipfile

from docx import Document
from docx.table import Table
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_DESCOMPACTADO = 50 * 1024 * 1024
MAX_PAGINAS = 100
MAX_CARACTERES = 60_000


class ArquivoInvalido(Exception):
    """A mensagem é mostrada a quem subiu o arquivo."""


def ler_txt(conteudo):
    if conteudo.startswith((b"\xff\xfe", b"\xfe\xff")):
        return conteudo.decode("utf-16")
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252")


def ler_docx(conteudo):
    # Um DOCX é um ZIP: confere o tamanho real antes de abrir.
    with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
        if sum(item.file_size for item in pacote.infolist()) > MAX_DESCOMPACTADO:
            raise ArquivoInvalido("O arquivo é grande demais depois de descompactado.")
    linhas = []
    for bloco in Document(io.BytesIO(conteudo)).iter_inner_content():
        if not isinstance(bloco, Table):
            linhas.append(bloco.text)
            continue
        for linha in bloco.rows:
            # Células mescladas se repetem na lista e pareceriam redundância.
            celulas = {id(c._tc): " ".join(c.text.split()) for c in linha.cells}
            linhas.append(" | ".join(celulas.values()))
    return "\n".join(linhas)


def ler_pdf(conteudo):
    paginas = PdfReader(io.BytesIO(conteudo)).pages
    if len(paginas) > MAX_PAGINAS:
        raise ArquivoInvalido(f"O PDF tem {len(paginas)} páginas. O limite é {MAX_PAGINAS}.")
    return "\n".join(pagina.extract_text() for pagina in paginas)


LEITORES = {"txt": ler_txt, "docx": ler_docx, "pdf": ler_pdf}


def ler(nome, conteudo):
    """Devolve o texto do arquivo ou levanta ArquivoInvalido."""
    if len(conteudo) > MAX_BYTES:
        raise ArquivoInvalido("O arquivo passa de 5 MB.")
    leitor = LEITORES.get(nome.rsplit(".", 1)[-1].lower())
    if leitor is None:
        raise ArquivoInvalido("Use um arquivo TXT, DOCX ou PDF.")
    try:
        texto = leitor(conteudo).strip()
    except ArquivoInvalido:
        raise
    except Exception as erro:
        raise ArquivoInvalido(
            "Não consegui ler o arquivo. Ele pode estar corrompido ou protegido por senha."
        ) from erro
    if not texto:
        raise ArquivoInvalido(
            "Não encontrei texto no arquivo. PDFs escaneados (só imagem) não são lidos."
        )
    if len(texto) > MAX_CARACTERES:
        total, limite = (f"{n:,}".replace(",", ".") for n in (len(texto), MAX_CARACTERES))
        raise ArquivoInvalido(
            f"O texto tem {total} caracteres e o limite é {limite}. Divida o documento em partes."
        )
    return texto
