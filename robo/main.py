"""Ponto de entrada: menu interativo ou execução por comando."""
import logging
import sys
from collections.abc import Callable

from config.settings import Config, ErroConfiguracao, carregar_config, descrever
from modules.logs import configurar_logs
from modules.lote import processar_lotes

log = logging.getLogger("robo")

COMANDOS = ("config", "lote", "desktop", "catalogo", "faturas",
            "erp", "portal", "email", "tudo")
ETAPAS_TUDO = ("lote", "catalogo", "faturas", "erp", "portal", "email")


def mostrar_config(config: Config) -> bool:
    print("\n".join(descrever(config)))
    return True


ACOES: dict[str, Callable[[Config], bool]] = {
    "config": mostrar_config,
    "lote": processar_lotes,
}


def executar(comando: str, config: Config) -> bool:
    if comando == "tudo":
        # lista completa: uma etapa com falha não impede as seguintes
        return all([executar(etapa, config) for etapa in ETAPAS_TUDO])
    acao = ACOES.get(comando)
    if acao is None:
        log.error("Comando '%s' ainda não implementado", comando)
        return False
    try:
        return acao(config)
    except Exception as erro:  # o robô nunca termina com traceback
        log.error("Falha no comando '%s': %s: %s", comando, type(erro).__name__, erro)
        return False


def menu(config: Config) -> int:
    while True:
        print()
        for numero, nome in enumerate(COMANDOS, start=1):
            print(f"{numero} - {nome}")
        print("0 - Sair")
        opcao = input("Opção: ").strip()
        if opcao == "0":
            return 0
        if opcao.isdecimal() and 1 <= int(opcao) <= len(COMANDOS):
            executar(COMANDOS[int(opcao) - 1], config)
        else:
            print("Opção inválida.")


def main(argumentos: list[str]) -> int:
    try:
        config = carregar_config()
        configurar_logs(config.saida_dir)
        limpar = "--limpar-estado" in argumentos
        argumentos = [a for a in argumentos if a != "--limpar-estado"]
        if len(argumentos) > 1 or (argumentos and argumentos[0] not in COMANDOS):
            print(f"Uso: python main.py [{'|'.join(COMANDOS)}] [--limpar-estado]")
            return 2
        if limpar:
            (config.estado_dir / "estado.json").unlink(missing_ok=True)
        if not argumentos:
            return menu(config)
        return 0 if executar(argumentos[0], config) else 1
    except ErroConfiguracao as erro:
        print(f"Configuração inválida: {erro}")
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\nExecução interrompida.")
        return 130
    except OSError as erro:
        print(f"Erro de arquivo: {erro}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
