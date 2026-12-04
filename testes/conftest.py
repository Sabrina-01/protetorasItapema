import os

# Por padrão os testes usam SQLite em memória, que some ao final de cada teste.
# Para testar no PostgreSQL (risco R5), defina BANCO_DE_TESTE com um banco SÓ de teste:
# os testes apagam todas as tabelas no final. Nunca use aqui o banco da associação.
os.environ["DATABASE_URL"] = os.environ.get("BANCO_DE_TESTE", "sqlite://")

import pytest

from app import app
from models import Voluntario, db

TOKEN = "token-de-teste"


@pytest.fixture
def cliente(tmp_path):
    app.config["TESTING"] = True
    # Fotos dos testes vão para uma pasta temporária
    app.config["PASTA_UPLOADS"] = str(tmp_path)
    # RF17 começa desligado em todo teste, como na configuração padrão
    app.config["CONSULTA_PUBLICA"] = False
    with app.app_context():
        db.create_all()
        criar_voluntario("Coordenação Teste", "coord@teste.com", "senha-coord", "coordenacao")
        criar_voluntario("Voluntária Teste", "vol@teste.com", "senha-vol1", "voluntario")
        cliente = app.test_client()
        # Coloca um token CSRF conhecido na sessão, para os formulários dos testes
        with cliente.session_transaction() as sessao:
            sessao["token_csrf"] = TOKEN
        yield cliente
        db.session.remove()
        db.drop_all()


def criar_voluntario(nome, email, senha, perfil):
    voluntario = Voluntario(nome=nome, email=email, perfil=perfil)
    voluntario.definir_senha(senha)
    db.session.add(voluntario)
    db.session.commit()
    return voluntario


def entrar(cliente, email, senha):
    dados = {"email": email, "senha": senha, "token_csrf": TOKEN}
    return cliente.post("/entrar", data=dados)


def buscar(email):
    return Voluntario.query.filter_by(email=email).first()
