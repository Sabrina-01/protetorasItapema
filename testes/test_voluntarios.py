from conftest import TOKEN, buscar, entrar


def dados_novo_voluntario():
    return {"nome": "Novo", "email": "novo@teste.com", "senha": "senha-nova1", "perfil": "voluntario", "token_csrf": TOKEN}


# RF04: voluntário comum não consegue cadastrar ninguém
def test_rf04_voluntario_comum_nao_cadastra(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    assert cliente.get("/voluntarios/novo").status_code == 403

    resposta = cliente.post("/voluntarios/novo", data=dados_novo_voluntario())
    assert resposta.status_code == 403
    assert buscar("novo@teste.com") is None


# RF04: a coordenação cadastra
def test_rf04_coordenacao_cadastra(cliente):
    entrar(cliente, "coord@teste.com", "senha-coord")
    cliente.post("/voluntarios/novo", data=dados_novo_voluntario())
    novo = buscar("novo@teste.com")
    assert novo is not None
    assert novo.perfil == "voluntario"


def test_coordenacao_desbloqueia_voluntario(cliente):
    for tentativa in range(5):
        entrar(cliente, "vol@teste.com", "senha-errada")
    assert buscar("vol@teste.com").bloqueado is True

    entrar(cliente, "coord@teste.com", "senha-coord")
    id_voluntaria = buscar("vol@teste.com").id
    cliente.post("/voluntarios/" + str(id_voluntaria) + "/desbloquear", data={"token_csrf": TOKEN})
    assert buscar("vol@teste.com").bloqueado is False


def test_voluntario_inativo_nao_entra(cliente):
    entrar(cliente, "coord@teste.com", "senha-coord")
    id_voluntaria = buscar("vol@teste.com").id
    cliente.post("/voluntarios/" + str(id_voluntaria) + "/ativo", data={"token_csrf": TOKEN})
    cliente.get("/sair")

    entrar(cliente, "vol@teste.com", "senha-vol1")
    assert cliente.get("/").status_code == 302
