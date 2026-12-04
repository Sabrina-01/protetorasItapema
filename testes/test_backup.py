import os
import sqlite3
import zipfile

import backup


def criar_banco_e_fotos(pasta):
    banco = os.path.join(str(pasta), "instance", "protetoras.db")
    fotos = os.path.join(str(pasta), "uploads")
    os.makedirs(os.path.dirname(banco))
    os.makedirs(fotos)
    conexao = sqlite3.connect(banco)
    conexao.execute("create table atendimento (id integer, local text)")
    conexao.execute("insert into atendimento values (1, 'Centro')")
    conexao.execute("insert into atendimento values (2, 'Morretes')")
    conexao.commit()
    conexao.close()
    with open(os.path.join(fotos, "a.png"), "wb") as arquivo:
        arquivo.write(b"\x89PNG\r\n\x1a\nfoto-a")
    with open(os.path.join(fotos, "b.jpg"), "wb") as arquivo:
        arquivo.write(b"\xff\xd8\xfffoto-b")
    return banco, fotos


def contar_atendimentos(banco):
    conexao = sqlite3.connect(banco)
    total = conexao.execute("select count(*) from atendimento").fetchone()[0]
    conexao.close()
    return total


# RNF07 / R3: apagar tudo e restaurar devolve os atendimentos e as fotos
def test_backup_e_restauracao(tmp_path):
    banco, fotos = criar_banco_e_fotos(tmp_path)
    arquivo = backup.fazer_backup(banco, fotos, os.path.join(str(tmp_path), "backups"), 7)

    os.remove(banco)
    for nome in os.listdir(fotos):
        os.remove(os.path.join(fotos, nome))

    assert backup.restaurar(arquivo, banco, fotos) is True
    assert contar_atendimentos(banco) == 2
    assert sorted(os.listdir(fotos)) == ["a.png", "b.jpg"]
    with open(os.path.join(fotos, "b.jpg"), "rb") as foto:
        assert foto.read() == b"\xff\xd8\xfffoto-b"


def test_guarda_so_os_ultimos(tmp_path):
    banco, fotos = criar_banco_e_fotos(tmp_path)
    destino = os.path.join(str(tmp_path), "backups")
    os.makedirs(destino)
    for dia in ["01", "02", "03", "04"]:
        open(os.path.join(destino, "backup_2026-11-" + dia + "_030000.zip"), "wb").close()
    backup.apagar_antigos(destino, 2)
    assert sorted(os.listdir(destino)) == ["backup_2026-11-03_030000.zip", "backup_2026-11-04_030000.zip"]


def test_arquivo_que_nao_e_backup_nao_altera_nada(tmp_path):
    banco, fotos = criar_banco_e_fotos(tmp_path)
    falso = os.path.join(str(tmp_path), "falso.zip")
    with zipfile.ZipFile(falso, "w") as arquivo_zip:
        arquivo_zip.writestr("outra_coisa.txt", "nada")
    assert backup.restaurar(falso, banco, fotos) is False
    assert contar_atendimentos(banco) == 2
