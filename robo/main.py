
from robo.config.settings import carregar_config, descrever

config = carregar_config()
from robo.modules.logs import configurar_logs

configurar_logs(config.saida_dir)
print("=== CONFIG CARREGADO ===")
for linha in descrever(config):
    print(linha)

# === PARTE 1 - LOTE ===
print("\n=== PARTE 1 - LOTE ===")
from robo.modules.lote import processar_lote
processar_lote(config)

# === PARTE 2 - CATALOGO ===
print("\n=== PARTE 2 - CATALOGO ===")
from robo.modules.catalogo import processar_catalogo
try:
    processar_catalogo(config)
except Exception as e:
    print(f"Catalogo falhou (servidor desligado?): {e}")

# === PARTE 3 - FATURAS ===
print("\n=== PARTE 3 - FATURAS ===")
from robo.modules.faturas import processar_faturas

caminho_relatorio = None

try:
    import asyncio
    caminho_relatorio = asyncio.run(processar_faturas(config))
except Exception as e:
    print(f"Erro ao processar faturas: {e}")

# === PARTE 4 - EMAIL ===
print("\n=== PARTE 4 - EMAIL ===")

if caminho_relatorio:
    from robo.modules.email import enviar_relatorio
    enviar_relatorio(config, caminho_relatorio)
else:
    print("E-mail não enviado: relatório não foi gerado.")