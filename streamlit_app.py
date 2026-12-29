"""App ao vivo do verificador de consistência: analisa o texto de quem usa.

A chave vem de st.secrets (ou do .env, no computador local).
"""

import html
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic
import streamlit as st
from dotenv import dotenv_values

import leitor
import verificar

PASTA = Path(__file__).parent
MODELO = "claude-haiku-5-5"
LIMITE_DIARIO = 100  # análises por dia, somando todos os usuários
BRASILIA = timezone(timedelta(hours=-3))
SEVERIDADES = ["alta", "média", "baixa"]
CORES = {
    "alta": ("#fde2e1", "#8f1d18"),
    "média": ("#fdecc8", "#744600"),
    "baixa": ("#dcefe3", "#1c5a36"),
}
TEXTO_LONGO = 3000


def sem_markdown(texto):
    """Evita que "R$" vire fórmula ou que o texto da IA vire link ou imagem."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!$~:<>|])", r"\\\1", texto)


def localizar(texto, achado):
    """Posição dos dois trechos no texto: lista de (início, fim, número)."""
    posicoes = []
    for numero in (1, 2):
        palavras = achado[f"trecho_{numero}"].split()
        if not palavras:
            continue
        # Aceita quebras de linha no meio do trecho, comuns em PDF.
        padrao = r"\s+".join(map(re.escape, palavras))
        for m in re.finditer(padrao, texto, re.IGNORECASE):
            # Se os dois trechos são iguais, o segundo é a próxima ocorrência.
            if all(m.end() <= i or m.start() >= f for i, f, _ in posicoes):
                posicoes.append((m.start(), m.end(), numero))
                break
    return posicoes


def destacar(texto, achado, posicoes, inteiro=True):
    """Devolve o texto em HTML com os trechos marcados.

    Com inteiro=False, mostra só as linhas marcadas e as vizinhas.
    """
    fundo, cor = CORES[achado["severidade"]]
    linhas, marcadas, inicio = [], set(), 0
    for bruta in texto.splitlines(keepends=True):
        linha, saida, cursor = bruta.rstrip(), "", 0
        for ini, fim, numero in sorted(posicoes):
            a, b = max(ini - inicio, 0), min(fim - inicio, len(linha))
            if a >= b:
                continue
            rotulo = f"<b>[{numero}]</b> " if ini >= inicio else ""
            saida += html.escape(linha[cursor:a]) + (
                f'<mark style="background:{fundo};color:{cor};padding:2px 4px;'
                f'border-radius:4px">{rotulo}{html.escape(linha[a:b])}</mark>'
            )
            cursor = b
            marcadas.add(len(linhas))
        saida += html.escape(linha[cursor:])
        titulo = len(linha) < 80 and (not linhas or re.match(r"\d+(\.\d+)*\.? ", linha))
        if saida:
            linhas.append(f"<p><b>{saida}</b></p>" if titulo else f"<p>{saida}</p>")
        inicio += len(bruta)
    if inteiro:
        return "".join(linhas)
    partes, anterior = [], -1
    for i in sorted({j for m in marcadas for j in range(m - 2, m + 3) if 0 <= j < len(linhas)}):
        if i > anterior + 1:
            partes.append("<p>[...]</p>")
        partes.append(linhas[i])
        anterior = i
    if anterior < len(linhas) - 1:
        partes.append("<p>[...]</p>")
    return "".join(partes)


def explorar(texto, achados, chave):
    """Filtros, lista de achados e trechos destacados."""
    esquerda, direita = st.columns([2, 3], gap="large")
    with esquerda:
        opcoes_tipo = sorted({a["tipo"] for a in achados})
        tipos = st.pills(
            "Tipo", opcoes_tipo, default=opcoes_tipo, selection_mode="multi",
            format_func=str.capitalize, key=f"{chave}_tipo",
        )
        severidades = st.pills(
            "Severidade", SEVERIDADES, default=SEVERIDADES, selection_mode="multi",
            format_func=str.capitalize, key=f"{chave}_severidade",
        )
        ordem = st.selectbox(
            "Ordenar por", ["Mais graves primeiro", "Ordem dada pelo Claude"],
            key=f"{chave}_ordem",
        )

        visiveis = [
            i for i, a in enumerate(achados)
            if a["tipo"] in tipos and a["severidade"] in severidades
        ]
        if ordem == "Mais graves primeiro":
            visiveis.sort(key=lambda i: SEVERIDADES.index(achados[i]["severidade"]))
        if not visiveis:
            st.info("Nenhum achado com esses filtros. Marque mais tipos ou severidades.")
            return
        escolhido = st.radio(
            f"Achados ({len(visiveis)} de {len(achados)})",
            visiveis,
            # O número deixa cada rótulo único; com rótulos iguais, o Streamlit
            # confunde as opções.
            format_func=lambda i: f"{i + 1}. {achados[i]['tipo'].capitalize()}, "
            f"severidade {achados[i]['severidade']}",
            captions=[sem_markdown(achados[i]["explicacao"]) for i in visiveis],
            key=f"{chave}_achado",
        )

    with direita:
        st.subheader("Trechos no documento")
        achado = achados[escolhido]
        posicoes = localizar(texto, achado)
        for numero in {1, 2} - {n for _, _, n in posicoes}:
            st.warning(
                f"Não consegui destacar o trecho {numero}. Confira se ele está no documento: "
                f"“{sem_markdown(achado[f'trecho_{numero}'])}”"
            )
        inteiro = len(texto) <= TEXTO_LONGO or st.toggle(
            "Mostrar documento inteiro", key=f"{chave}_inteiro"
        )
        if inteiro or posicoes:
            with st.container(border=True):
                st.html(destacar(texto, achado, posicoes, inteiro))


def segredo(nome):
    """Lê de st.secrets e, se não houver, do .env local."""
    try:
        return str(st.secrets[nome])
    except (FileNotFoundError, KeyError):
        return dotenv_values(PASTA / ".env").get(nome) or ""


@st.cache_resource
def contador():
    """Compartilhado por todas as sessões; zera se o app reiniciar."""
    return {"dia": None, "usos": 0, "trava": threading.Lock()}


def reservar_analise():
    """Conta mais uma análise hoje. Devolve False se o limite já foi atingido."""
    uso, hoje = contador(), datetime.now(BRASILIA).date()
    with uso["trava"]:
        if uso["dia"] != hoje:
            uso["dia"], uso["usos"] = hoje, 0
        if uso["usos"] >= LIMITE_DIARIO:
            return False
        uso["usos"] += 1
        return True


def carregar_exemplo():
    st.session_state["texto"] = verificar.TEXTO
    st.session_state.pop("erro_arquivo", None)


def carregar_arquivo():
    arquivo = st.session_state["arquivo"]
    st.session_state.pop("erro_arquivo", None)
    if arquivo is None:
        return
    try:
        st.session_state["texto"] = leitor.ler(arquivo.name, arquivo.getvalue())
    except leitor.ArquivoInvalido as erro:
        st.session_state["erro_arquivo"] = str(erro)


def executar(texto, chave):
    """Roda a análise de verificar.py. Devolve (resultado, mensagem de erro)."""
    try:
        cliente = anthropic.Anthropic(api_key=chave, timeout=180)
        achados, modelo = verificar.analisar(cliente, texto, MODELO)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        return None, "A chave configurada no app foi recusada. Avise quem administra o app."
    except anthropic.RateLimitError:
        return None, "O limite de uso foi atingido. Espere um pouco e tente de novo."
    except anthropic.APIStatusError as erro:
        return None, f"A API da Anthropic devolveu o erro {erro.status_code}. Tente mais tarde."
    except anthropic.APIConnectionError:
        return None, "Não consegui falar com a API da Anthropic. Tente de novo."
    except RuntimeError:
        return None, "O Claude não concluiu a análise. Tente de novo ou use um texto menor."
    return {"texto": texto, "achados": achados, "modelo": modelo}, None


def mostrar_validacao(achados):
    """Só vale para o exemplo, que tem gabarito."""
    av = verificar.avaliar(achados)
    plantados = verificar.PLANTADOS
    col_recall, col_precisao = st.columns(2)
    col_recall.metric(
        "Recall", f"{len(av['encontrados'])}/{len(plantados)} ({verificar.porcento(av['recall'])})"
    )
    col_precisao.metric(
        "Precisão", f"{av['corretos']}/{av['total']} ({verificar.porcento(av['precisao'])})"
    )
    st.dataframe(
        [
            {
                "Problema plantado": p["descricao"],
                "Tipo": p["tipo"].capitalize(),
                "Encontrado": "Sim" if p["id"] in av["encontrados"] else "Não",
            }
            for p in plantados
        ],
        hide_index=True,
    )


def mostrar_resultado(resultado, rodada):
    achados = resultado["achados"]
    st.header("Resultado")
    st.caption(f"{len(achados)} achados. Modelo: {resultado['modelo']}.")
    eh_exemplo = resultado["texto"].strip() == verificar.TEXTO.strip()
    nomes = ["Achados", "Tabela"] + (["Validação do exemplo"] if eh_exemplo else [])
    abas = st.tabs(nomes)
    with abas[0]:
        if achados:
            explorar(resultado["texto"], achados, f"rodada{rodada}")
        else:
            st.success("O Claude não apontou redundâncias nem conflitos neste texto.")
    with abas[1]:
        st.dataframe(
            [
                {
                    "Nº": i,
                    "Tipo": a["tipo"].capitalize(),
                    "Severidade": a["severidade"].capitalize(),
                    "Trecho 1": a["trecho_1"],
                    "Trecho 2": a["trecho_2"],
                    "Explicação": a["explicacao"],
                }
                for i, a in enumerate(achados, 1)
            ],
            hide_index=True,
        )
    if eh_exemplo:
        with abas[2]:
            mostrar_validacao(achados)


st.set_page_config(page_title="Verificador de consistência", layout="wide")
st.title("Verificador de consistência de documentos")
st.write(
    "O Claude lê o seu texto e aponta trechos redundantes (dizem a mesma coisa) e "
    "conflitantes (não podem ser verdadeiros ao mesmo tempo). Cole um texto, suba um "
    "arquivo ou carregue o exemplo."
)

with st.expander("Como funciona"):
    st.markdown(
        f"""
**Método: a IA julga, o código mede**
- O texto é enviado ao Claude (`{MODELO}`), que devolve os achados em JSON: tipo, dois trechos, explicação e severidade.
- O código localiza e destaca os trechos no texto, e avisa quando não encontra algum.
- O exemplo tem {len(verificar.PLANTADOS)} problemas plantados de propósito, que não são informados ao Claude. Nele, o código calcula **recall** (quantos dos plantados foram encontrados) e **precisão** (quantos dos achados correspondem a um plantado).
- No seu texto não há recall nem precisão, porque não existe gabarito.

**Limites**
- A IA pode deixar passar problemas ou apontar algo que não é problema. Confira cada achado.
- O resultado pode mudar de uma execução para outra. O exemplo é curto e tem problemas evidentes, então não garante o mesmo desempenho em textos longos.
- A severidade é julgamento da IA e não foi validada.
- O limite é de {leitor.MAX_CARACTERES // 1000} mil caracteres. PDFs escaneados não são lidos.
- O app faz até {LIMITE_DIARIO} análises por dia, somando todos os usuários.

**Dados fictícios/públicos:** o relatório, o programa e o município do exemplo são inventados.
"""
    )

st.warning(
    "Não use textos confidenciais ou com dados pessoais. O conteúdo passa pelo servidor "
    "deste app e é enviado à Anthropic."
)

st.button("Carregar exemplo", on_click=carregar_exemplo)
st.file_uploader(
    "Subir arquivo (TXT, DOCX ou PDF com texto, até 5 MB)",
    type=list(leitor.LEITORES), key="arquivo", on_change=carregar_arquivo,
)
if "erro_arquivo" in st.session_state:
    st.error(st.session_state["erro_arquivo"])
texto = st.text_area(
    "Texto a analisar", key="texto", height=300, max_chars=leitor.MAX_CARACTERES,
    placeholder="Cole aqui o texto do documento",
)

chave_api = segredo("ANTHROPIC_API_KEY")
if not chave_api:
    st.error("Falta ANTHROPIC_API_KEY na configuração do app.")

if st.button("Analisar", type="primary", disabled=not chave_api):
    st.session_state.pop("resultado", None)
    if not texto.strip():
        st.error("Escreva um texto, suba um arquivo ou carregue o exemplo.")
    elif not reservar_analise():
        st.error("O app atingiu o limite de análises de hoje. Volte amanhã.")
    else:
        with st.spinner("Analisando o texto"):
            resultado, erro = executar(texto, chave_api)
        if erro:
            st.error(erro)
        else:
            # O número novo zera os filtros da análise anterior.
            st.session_state["rodada"] = st.session_state.get("rodada", 0) + 1
            st.session_state["resultado"] = resultado

if "resultado" in st.session_state:
    mostrar_resultado(st.session_state["resultado"], st.session_state["rodada"])
