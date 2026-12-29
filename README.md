# Verificador de consistência de documentos

Prova de conceito que usa o Claude para encontrar, em um texto, trechos **redundantes** (dizem a mesma coisa) e **conflitantes** (não podem ser verdadeiros ao mesmo tempo).

## Como testar com o seu texto

1. Abra o app e cole um texto, suba um arquivo (TXT, DOCX ou PDF com texto) ou clique em **Carregar exemplo**.
2. Clique em **Analisar**. Filtre os achados e escolha um para ver os dois trechos destacados no texto.

Não use textos confidenciais ou com dados pessoais: o conteúdo passa pelo servidor do app e é enviado à Anthropic.

## Como funciona

A IA julga e o código mede:

1. O app envia o texto ao Claude Haiku, que devolve os achados em JSON: tipo, dois trechos, explicação e severidade. A função é a mesma do script original, `verificar.py`.
2. O código localiza e destaca os trechos no texto, e avisa quando não encontra algum.
3. No exemplo, o código compara os achados com 5 problemas plantados de propósito, que não são informados ao Claude, e calcula recall e precisão.

## Evidência do script original

O `verificar.py` roda no terminal com o Claude Opus e gera um HTML e um PNG. Na execução abaixo, ele encontrou os 5 problemas plantados e não apontou nenhum falso (recall 5/5, precisão 5/5). O app usa o Haiku, então o resultado dele pode ser diferente.

![Achados do Claude no relatório fictício](evidencias/achados.png)

## Limites

- A IA pode deixar passar problemas ou apontar algo que não é problema. Confira cada achado.
- O resultado pode mudar de uma execução para outra. O exemplo é curto e tem problemas evidentes, então não garante o mesmo desempenho em textos longos.
- A severidade é julgamento da IA e não foi validada.
- Um texto novo não tem gabarito, então não há recall nem precisão.
- Máximo de 60 mil caracteres, 5 MB e 100 páginas (PDF). PDFs escaneados não são lidos. Em DOCX, cabeçalhos, rodapés e notas ficam de fora.

## Dados

Dados fictícios/públicos: o relatório, o programa e o município do exemplo são inventados.

## Rodar no seu computador

Copie `.env.example` para `.env` e preencha `ANTHROPIC_API_KEY`.

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Para rodar o script original:

```
pip install playwright==1.66.1
playwright install chromium
python verificar.py
```

## Publicar no Streamlit Community Cloud

Cadastre `ANTHROPIC_API_KEY` nos Secrets do app, nunca no repositório. O app não tem senha: quem tiver o link pode rodar análises na conta dona da chave. Ele para em 100 análises por dia, somando todos os usuários (`LIMITE_DIARIO` em `streamlit_app.py`), mas a contagem zera se o app reiniciar. Por isso, defina também um limite de gasto no Console da Anthropic.
