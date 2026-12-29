"""Exibe o resultado já gerado por verificar.py. Não chama a API nem usa chave."""

from pathlib import Path

import streamlit as st

IMAGEM = Path(__file__).parent / "evidencias" / "achados.png"

st.set_page_config(page_title="Verificador de consistência")

st.title("Verificador de consistência de documentos")
st.write(
    "Esta prova de conceito usa o Claude para encontrar trechos redundantes e "
    "conflitantes em um relatório. O resultado abaixo foi gerado antes e está salvo "
    "no repositório: o app só o exibe, sem chamar a IA."
)

with st.expander("Como funciona"):
    st.markdown(
        """
**Método: a IA interpreta, o código mede**
- O Claude lê o relatório e devolve os achados em JSON: tipo, dois trechos, explicação e severidade.
- O código compara os achados com 5 problemas plantados de propósito, que não são informados ao Claude, e calcula recall e precisão.
- **Recall** é quantos dos problemas plantados foram encontrados. **Precisão** é quantos dos achados correspondem a um problema plantado.

**Limites**
- O resultado vem de uma única execução, com um texto curto e problemas evidentes. Ele não garante o mesmo desempenho em relatórios longos ou com contradições sutis.
- A severidade é julgamento da IA e não foi validada.

**Dados fictícios/públicos:** o relatório, o programa e o município são inventados.
"""
    )

st.image(str(IMAGEM), caption="Achados do Claude no relatório fictício")
