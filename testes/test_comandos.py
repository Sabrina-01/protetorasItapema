from app import app
from conftest import buscar, entrar


def test_comando_criar_coordenacao(cliente):
    executor = app.test_cli_runner()
    respostas = "Nova Coordenação\nnova@teste.com\nsenha-nova1\nsenha-nova1\n"
    resultado = executor.invoke(args=["criar-coordenacao"], input=respostas)
    assert "Coordenação criada" in resultado.output
    assert buscar("nova@teste.com").perfil == "coordenacao"


# Caso em que a própria coordenação fica bloqueada (RNF09)
def test_comando_desbloquear(cliente):
    for tentativa in range(5):
        entrar(cliente, "coord@teste.com", "senha-errada")
    assert buscar("coord@teste.com").bloqueado is True

    executor = app.test_cli_runner()
    resultado = executor.invoke(args=["desbloquear", "coord@teste.com"])
    assert "Acesso desbloqueado" in resultado.output
    assert buscar("coord@teste.com").bloqueado is False
