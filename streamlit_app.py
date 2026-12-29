"""Explora o resultado já gerado por verificar.py. Não chama a API nem usa chave."""

import html
import json
import re
from pathlib import Path

import streamlit as st

PASTA = Path(__file__).parent
SEVERIDADES = ["alta", "média", "baixa"]
CORES = {
    "alta": ("#fde2e1", "#8f1d18"),
    "média": ("#fdecc8", "#744600"),
    "baixa": ("#dcefe3", "#1c5a36"),
}


def destacar(texto, achado):
    """Devolve o relatório em HTML, com os dois trechos do achado marcados."""
    fundo, cor = CORES[achado["severidade"]]
    corpo = html.escape(texto)
    for numero in (1, 2):
        trecho = html.escape(achado[f"trecho_{numero}"])
        marca = (
            f'<mark style="background:{fundo};color:{cor};padding:2px 4px;border-radius:4px">'
            f"<b>[{numero}]</b> {trecho}</mark>"
        )
        corpo = corpo.replace(trecho, marca, 1)
    linhas = []
    for i, linha in enumerate(corpo.splitlines()):
        titulo = i == 0 or re.match(r"\d+\. ", linha)
        if linha:
            linhas.append(f"<p><b>{linha}</b></p>" if titulo else f"<p>{linha}</p>")
    return "".join(linhas)


def fracao(parte, total):
    return f"{parte}/{total} ({parte / total:.0%})" if total else "n/d"


dados = json.loads((PASTA / "resultado.json").read_text(encoding="utf-8"))
achados, plantados = dados["achados"], dados["plantados"]
encontrados = {a["plantado"] for a in achados if a["plantado"]}

st.set_page_config(page_title="Verificador de consistência", layout="wide")
st.title("Verificador de consistência de documentos")
st.write(
    "O Claude leu um relatório fictício e apontou trechos redundantes e conflitantes. "
    "Filtre os achados e escolha um para ver os dois trechos destacados no relatório. "
    "O resultado foi gerado antes: o app não chama a IA."
)

with st.expander("Como funciona"):
    st.markdown(
        f"""
**Método: a IA julga, o código mede**
- Antes da publicação, o Claude (`{dados["modelo"]}`) leu o relatório e devolveu os achados em JSON: tipo, dois trechos, explicação e severidade.
- O código compara os achados com {len(plantados)} problemas plantados de propósito, que não foram informados ao Claude.
- **Recall** é quantos dos problemas plantados foram encontrados. **Precisão** é quantos dos achados correspondem a um problema plantado.
- Este app só lê o arquivo `resultado.json`. Os filtros e os destaques são Python puro.

**Limites**
- O resultado vem de uma única execução, com um texto curto e problemas evidentes. Ele não garante o mesmo desempenho em relatórios longos ou com contradições sutis.
- A severidade é julgamento da IA e não foi validada.

**Dados fictícios/públicos:** o relatório, o programa e o município são inventados.
"""
    )

aba_achados, aba_validacao, aba_evidencia = st.tabs(["Achados", "Validação", "Evidência"])

with aba_achados:
    esquerda, direita = st.columns([2, 3], gap="large")
    with esquerda:
        opcoes_tipo = sorted({a["tipo"] for a in achados})
        tipos = st.pills(
            "Tipo", opcoes_tipo, default=opcoes_tipo, selection_mode="multi",
            format_func=str.capitalize,
        )
        severidades = st.pills(
            "Severidade", SEVERIDADES, default=SEVERIDADES, selection_mode="multi",
            format_func=str.capitalize,
        )
        ordem = st.selectbox("Ordenar por", ["Mais graves primeiro", "Ordem dada pelo Claude"])

        visiveis = [
            i for i, a in enumerate(achados)
            if a["tipo"] in tipos and a["severidade"] in severidades
        ]
        if ordem == "Mais graves primeiro":
            visiveis.sort(key=lambda i: SEVERIDADES.index(achados[i]["severidade"]))

        escolhido = None
        if visiveis:
            escolhido = st.radio(
                f"Achados ({len(visiveis)} de {len(achados)})",
                visiveis,
                # O número deixa cada rótulo único; com rótulos iguais, o Streamlit
                # confunde as opções. É a mesma numeração da imagem de evidência.
                format_func=lambda i: f"{i + 1}. {achados[i]['tipo'].capitalize()}, "
                f"severidade {achados[i]['severidade']}",
                captions=[achados[i]["explicacao"] for i in visiveis],
            )
        else:
            st.info("Nenhum achado com esses filtros. Marque mais tipos ou severidades.")

    with direita:
        if escolhido is not None:
            st.subheader("Trechos no relatório")
            with st.container(border=True):
                st.html(destacar(dados["texto"], achados[escolhido]))

with aba_validacao:
    col_recall, col_precisao = st.columns(2)
    col_recall.metric("Recall", fracao(len(encontrados), len(plantados)))
    col_precisao.metric(
        "Precisão", fracao(sum(bool(a["plantado"]) for a in achados), len(achados))
    )
    st.dataframe(
        [
            {
                "Problema plantado": p["descricao"],
                "Tipo": p["tipo"].capitalize(),
                "Encontrado": "Sim" if p["id"] in encontrados else "Não",
            }
            for p in plantados
        ],
        hide_index=True,
    )

with aba_evidencia:
    st.image(
        str(PASTA / "evidencias" / "achados.png"),
        caption="Imagem gerada pelo verificar.py na mesma execução",
        width=900,
    )
