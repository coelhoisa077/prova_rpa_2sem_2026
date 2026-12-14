# Robô de Contas a Pagar (ContaFacil BPO)

## Estado atual
Prontos: `config`, `lote`, menu, logs e testes.
Pendentes: `desktop`, `catalogo`, `faturas`, `erp`, `portal`, `email`
(respondem "ainda não implementado" com código de saída 1; `tudo` também sai com 1).

## Arquitetura
```mermaid
flowchart LR
  main[main.py] --> cfg[config/settings.py]
  main --> logs[modules/logs.py]
  main --> lote[modules/lote.py]
  lote --> norm[modules/normalizacao.py]
  lote --> cad[modules/cadastro.py]
  dados[(dados/)] --> lote --> saida[(saida/lote_resultado.csv)]
```

## Instalar e executar (Python 3.10+)
    python -m venv .venv
    .venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
    pip install -r requirements.txt
    copy .env.example .env          # Linux/macOS: cp
    python main.py                  # menu
    python main.py config
    python main.py lote
    python -m pytest

Variável vazia no `.env` usa o valor padrão. Credenciais não têm padrão.

## Decisões e limitações
Decisões:
1. `Decimal` para valores; `float` descartado por erro de arredondamento na comparação com o limite.
2. Regras puras separadas da leitura de arquivos; um único script foi descartado porque impediria testar sem arquivos.
3. Sem cadastro legível, o lote não é processado; seguir sem a categoria poderia aprovar Marketing acima do limite.
4. O `lote_resultado.csv` anterior é apagado no início, para o ERP não lançar dados antigos.

Limitações conhecidas:
- A validação aceita só CNPJ numérico (14 dígitos, como pede o enunciado). O CNPJ alfanumérico
  seria rejeitado. Correção: calcular os dígitos usando o código ASCII de cada caractere menos 48.
- Vencimento inválido não muda o status (o enunciado não define um): o texto original é mantido
  e sai um WARNING. Correção: criar um status de revisão, se o professor permitir.
- O enunciado não informa os nomes das colunas de `fornecedores.xlsx`; o código procura
  cabeçalhos com "cnpj"/"documento" e "categoria" na primeira aba. Conferir com o arquivo real.
