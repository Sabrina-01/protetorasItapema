# Cópia de segurança do banco SQLite e das fotos (RNF07, risco R3).
#
# Uso:
#   python backup.py                         cria backups/backup_AAAA-MM-DD_HHMMSS.zip
#   python backup.py --restaurar ARQUIVO.zip devolve o banco e as fotos de um backup
#
# Para restaurar, pare o sistema antes (na hospedagem: restaurar e depois recarregar o site).
# O backup fica no mesmo servidor: baixe uma cópia para outro lugar com frequência,
# senão uma perda do servidor leva o backup junto.

import os
import sqlite3
import sys
import zipfile

from models import agora

PASTA = os.path.dirname(os.path.abspath(__file__))
BANCO = os.path.join(PASTA, "instance", "protetoras.db")
FOTOS = os.path.join(PASTA, "uploads")
BACKUPS = os.path.join(PASTA, "backups")
MANTER = 7  # quantos backups guardar; os mais antigos são apagados


def fazer_backup(banco, fotos, destino, manter):
    os.makedirs(destino, exist_ok=True)
    caminho = os.path.join(destino, "backup_" + agora().strftime("%Y-%m-%d_%H%M%S") + ".zip")

    # A função backup do SQLite faz uma cópia íntegra mesmo com o sistema em uso
    copia = os.path.join(destino, "copia_temporaria.db")
    origem = sqlite3.connect(banco)
    alvo = sqlite3.connect(copia)
    origem.backup(alvo)
    alvo.close()
    origem.close()

    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as arquivo_zip:
        arquivo_zip.write(copia, "protetoras.db")
        for nome in os.listdir(fotos):
            if nome.endswith(".jpg") or nome.endswith(".png"):
                arquivo_zip.write(os.path.join(fotos, nome), "uploads/" + nome)
    os.remove(copia)

    apagar_antigos(destino, manter)
    return caminho


def apagar_antigos(destino, manter):
    nomes = []
    for nome in os.listdir(destino):
        if nome.startswith("backup_") and nome.endswith(".zip"):
            nomes.append(nome)
    nomes.sort()  # o nome tem a data, então a ordem alfabética é a ordem do tempo
    while len(nomes) > manter:
        os.remove(os.path.join(destino, nomes[0]))
        nomes.pop(0)


def restaurar(arquivo, banco, fotos):
    with zipfile.ZipFile(arquivo) as arquivo_zip:
        if "protetoras.db" not in arquivo_zip.namelist():
            print("Esse arquivo não é um backup do sistema. Nada foi alterado.")
            return False

        os.makedirs(os.path.dirname(banco), exist_ok=True)
        os.makedirs(fotos, exist_ok=True)
        # Arquivos auxiliares do modo WAL do banco antigo não podem ficar junto do banco restaurado
        for sufixo in ["-wal", "-shm"]:
            if os.path.exists(banco + sufixo):
                os.remove(banco + sufixo)

        with open(banco, "wb") as saida:
            saida.write(arquivo_zip.read("protetoras.db"))

        for nome in arquivo_zip.namelist():
            if nome.startswith("uploads/"):
                # basename: um nome estranho dentro do zip não consegue gravar fora da pasta de fotos
                destino = os.path.join(fotos, os.path.basename(nome))
                with open(destino, "wb") as saida:
                    saida.write(arquivo_zip.read(nome))
    return True


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--restaurar":
        resposta = input("Isso troca o banco atual pelo do backup. Digite SIM para confirmar: ")
        if resposta.strip() != "SIM":
            print("Nada foi alterado.")
        elif restaurar(sys.argv[2], BANCO, FOTOS):
            print("Restaurado. Recarregue o sistema.")
    else:
        print("Backup criado: " + fazer_backup(BANCO, FOTOS, BACKUPS, MANTER))
