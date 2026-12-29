# Verificador de consistência de documentos

Prova de conceito que usa o Claude para encontrar, em um relatório, trechos **redundantes** (dizem a mesma coisa) e **conflitantes** (não podem ser verdadeiros ao mesmo tempo).

![Achados do Claude no relatório fictício](evidencias/achados.png)

## Como funciona

A IA interpreta e o código mede:

1. `verificar.py` envia um relatório fictício ao Claude, que devolve os achados em JSON: tipo, dois trechos, explicação e severidade.
2. O código compara os achados com 5 problemas plantados de propósito, que não são informados ao Claude, e calcula recall e precisão.
3. O resultado é salvo em `resultado.json` e em um PNG, na pasta `evidencias/`.
4. `streamlit_app.py` carrega o JSON e permite filtrar por tipo e severidade, reordenar e abrir cada achado com os dois trechos destacados no relatório. Não chama a API, não precisa de chave e não gera custo de IA.

Na execução publicada, o Claude encontrou os 5 problemas plantados e não apontou nenhum falso (recall 5/5, precisão 5/5).

## Limites

- Foi uma única execução, com um texto curto e problemas evidentes. O resultado não garante o mesmo desempenho em relatórios longos ou com contradições sutis.
- A severidade é julgamento da IA e não foi validada.
- Um achado fora do gabarito conta como erro, mesmo que seja um problema real não plantado.

## Dados

Dados fictícios/públicos: o relatório, o programa e o município são inventados.

## Abrir o app

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Gerar de novo (opcional, usa a API e tem custo)

Copie `.env.example` para `.env`, preencha `ANTHROPIC_API_KEY` e rode:

```
pip install anthropic==2.25.0 playwright==1.66.1 python-dotenv==1.2.4
playwright install chromium
python verificar.py
```
