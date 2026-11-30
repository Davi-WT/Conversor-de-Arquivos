import ctypes
import winreg
from pathlib import Path

from conversoes import EXTENSOES_CONHECIDAS


APLICATIVO = r"Software\Classes\Applications\ConversorArquivos.exe"
MENU = r"Software\Classes\*\shell\Davi.ConversorArquivos"
COMANDO = r"shell\open\command"


def gravar(chave: str, valores: dict):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, chave) as registro:
        for nome, valor in valores.items():
            winreg.SetValueEx(registro, nome, 0, winreg.REG_SZ, valor)


def registrar(executavel: Path):
    executavel = executavel.resolve(strict=True)
    comando = f'"{executavel}" "%1"'
    icone = f'"{executavel}",0'
    gravar(APLICATIVO, {"FriendlyAppName": "Conversor de Arquivos"})
    gravar(f"{APLICATIVO}\\DefaultIcon", {"": icone})
    gravar(f"{APLICATIVO}\\{COMANDO}", {"": comando})
    gravar(f"{APLICATIVO}\\SupportedTypes", {f".{extensao}": "" for extensao in EXTENSOES_CONHECIDAS})
    gravar(f"{MENU}\\command", {"": comando})
    gravar(MENU, {"": "Converter arquivo…", "Icon": icone, "MultiSelectModel": "Single"})
    atualizar_explorador()


def remover_chave(chave: str):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave) as registro:
            quantidade, _, _ = winreg.QueryInfoKey(registro)
            filhos = [winreg.EnumKey(registro, indice) for indice in range(quantidade)]
    except FileNotFoundError:
        return
    for filho in filhos:
        remover_chave(f"{chave}\\{filho}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, chave)


def remover():
    remover_chave(MENU)
    remover_chave(APLICATIVO)
    atualizar_explorador()


def esta_registrado(executavel: Path) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"{MENU}\\command") as registro:
            return winreg.QueryValueEx(registro, "")[0] == f'"{executavel.resolve()}" "%1"'
    except FileNotFoundError:
        return False


def atualizar_explorador():
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
