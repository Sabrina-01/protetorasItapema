import os
from datetime import date, timedelta

import carregar_exemplos
from app import app
from models import TIPOS_DE_ACAO, Atendimento, Evidencia, Voluntario, hoje
from test_consultas import criar_atendimento


def test_carga_cria_os_dados_esperados(cliente):
    carregar_exemplos.carregar(quantidade=300, fotos=10)

    exemplos = Voluntario.query.filter(Voluntario.email.endswith("@exemplo.org")).all()
    assert len(exemplos) == 6
    for voluntario in exemplos:
        assert voluntario.nome.startswith("EXEMPLO")

    atendimentos = Atendimento.query.all()
    assert len(atendimentos) == 300
    tipos_usados = set()
    for atendimento in atendimentos:
        assert atendimento.animal_ou_familia.startswith("EXEMPLO")
        assert hoje() - timedelta(days=364) <= atendimento.data <= hoje()
        tipos_usados.add(atendimento.tipo_de_acao)
    assert tipos_usados == set(TIPOS_DE_ACAO.keys())

    evidencias = Evidencia.query.all()
    assert len(evidencias) == 10
    for evidencia in evidencias:
        caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)
        assert os.path.exists(caminho)


def test_rodar_duas_vezes_nao_duplica(cliente):
    assert carregar_exemplos.carregar(quantidade=50, fotos=2) is True
    assert carregar_exemplos.carregar(quantidade=50, fotos=2) is False
    assert Atendimento.query.count() == 50
    assert Voluntario.query.filter(Voluntario.email.endswith("@exemplo.org")).count() == 6


# A limpeza tira só o que é EXEMPLO; registro real fica
def test_limpar_apaga_so_exemplos(cliente):
    criar_atendimento(date(2026, 1, 5), "orientacao", "Atendimento real", "vol@teste.com")
    carregar_exemplos.carregar(quantidade=50, fotos=3)
    carregar_exemplos.limpar()

    assert Atendimento.query.count() == 1
    assert Atendimento.query.first().local == "Atendimento real"
    assert Voluntario.query.filter(Voluntario.email.endswith("@exemplo.org")).count() == 0
    assert Voluntario.query.count() == 2
    assert os.listdir(app.config["PASTA_UPLOADS"]) == []
