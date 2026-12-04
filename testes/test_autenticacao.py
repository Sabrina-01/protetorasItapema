from conftest import TOKEN, buscar, entrar


# RNF05: quem não entrou no sistema é mandado para a tela de login
def test_rnf05_rota_sem_login_e_negada(cliente):
    rotas = ["/", "/voluntarios", "/voluntarios/novo", "/minha-senha", "/atendimentos/novo", "/atendimentos/1", "/atendimentos", "/relatorios", "/relatorios/previa"]
    for rota in rotas:
        resposta = cliente.get(rota)
        assert resposta.status_code == 302
        assert "/entrar" in resposta.headers["Location"]


# RNF08: a senha não fica guardada como texto
def test_rnf08_senha_guardada_com_hash(cliente):
    voluntaria = buscar("vol@teste.com")
    assert voluntaria.senha_hash != "senha-vol1"
    assert "senha-vol1" not in voluntaria.senha_hash
    assert voluntaria.senha_hash.startswith("scrypt:") or voluntaria.senha_hash.startswith("pbkdf2:")
    assert voluntaria.confere_senha("senha-vol1")


# RNF09: o bloqueio acontece no 5º erro seguido, nem antes nem depois
def test_rnf09_bloqueio_no_quinto_erro(cliente):
    for tentativa in range(4):
        entrar(cliente, "vol@teste.com", "senha-errada")
    assert buscar("vol@teste.com").bloqueado is False

    resposta = entrar(cliente, "vol@teste.com", "senha-errada")
    assert buscar("vol@teste.com").bloqueado is True
    assert "bloqueado" in resposta.get_data(as_text=True)

    # Bloqueado, nem a senha certa funciona
    entrar(cliente, "vol@teste.com", "senha-vol1")
    resposta = cliente.get("/")
    assert resposta.status_code == 302


# RNF09: o contador é de erros consecutivos, então um acerto zera a contagem
def test_rnf09_acerto_zera_contagem(cliente):
    for tentativa in range(4):
        entrar(cliente, "vol@teste.com", "senha-errada")
    entrar(cliente, "vol@teste.com", "senha-vol1")
    assert buscar("vol@teste.com").tentativas_erradas == 0
    assert buscar("vol@teste.com").bloqueado is False


def test_login_correto_entra(cliente):
    resposta = entrar(cliente, "vol@teste.com", "senha-vol1")
    assert resposta.status_code == 302
    assert cliente.get("/").status_code == 200


# Proteção CSRF: formulário enviado sem o token é recusado
def test_envio_sem_token_csrf_e_recusado(cliente):
    resposta = cliente.post("/entrar", data={"email": "vol@teste.com", "senha": "senha-vol1"})
    assert resposta.status_code == 400

    resposta = cliente.post("/entrar", data={"email": "vol@teste.com", "senha": "senha-vol1", "token_csrf": "token-falso"})
    assert resposta.status_code == 400


def test_trocar_a_propria_senha(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = {"senha_atual": "senha-vol1", "nova_senha": "nova-senha-123", "confirmacao": "nova-senha-123", "token_csrf": TOKEN}
    cliente.post("/minha-senha", data=dados)
    assert buscar("vol@teste.com").confere_senha("nova-senha-123")
