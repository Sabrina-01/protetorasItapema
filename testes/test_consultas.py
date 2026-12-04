from datetime import date

from conftest import buscar, entrar
from models import Atendimento, db


def criar_atendimento(data, tipo, local, email_do_voluntario):
    atendimento = Atendimento(
        data=data,
        tipo_de_acao=tipo,
        local=local,
        animal_ou_familia="Exemplo",
        voluntario_id=buscar(email_do_voluntario).id,
    )
    db.session.add(atendimento)
    db.session.commit()


# Três atendimentos de exemplo, cada um com um local diferente para achar na página
def criar_exemplos():
    criar_atendimento(date(2026, 1, 10), "doacao_racao", "Morro do Boi", "vol@teste.com")
    criar_atendimento(date(2026, 3, 15), "recolhimento", "Centro", "vol@teste.com")
    criar_atendimento(date(2026, 6, 20), "doacao_racao", "Bairro Morretes", "coord@teste.com")


def pagina(cliente, filtros):
    return cliente.get("/atendimentos", query_string=filtros).get_data(as_text=True)


def test_rnf05_historico_sem_login_e_negado(cliente):
    resposta = cliente.get("/atendimentos")
    assert resposta.status_code == 302
    assert "/entrar" in resposta.headers["Location"]


# RF07 e RF15: lista tudo e mostra data, tipo, local, animal/família e responsável
def test_rf07_rf15_lista_com_todos_os_dados(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {})
    assert "3 atendimentos encontrados" in html
    assert "15/03/2026" in html
    assert "Recolhimento de animal" in html
    assert "Centro" in html
    assert "Exemplo" in html
    assert "Voluntária Teste" in html


# RN04: um voluntário vê o atendimento registrado por outra pessoa, com o nome de quem registrou
def test_rn04_historico_visivel_a_outro_voluntario(cliente):
    criar_atendimento(date(2026, 6, 20), "orientacao", "Local da coordenação", "coord@teste.com")
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {})
    assert "Local da coordenação" in html
    assert "Coordenação Teste" in html


def test_ordem_do_mais_recente_ao_mais_antigo(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {})
    assert html.index("Bairro Morretes") < html.index("Centro") < html.index("Morro do Boi")


# RF08: período, com as duas pontas incluídas
def test_rf08_filtro_por_periodo(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"inicio": "2026-02-01", "fim": "2026-04-30"})
    assert "Centro" in html
    assert "Morro do Boi" not in html
    assert "Bairro Morretes" not in html

    html = pagina(cliente, {"inicio": "2026-03-15", "fim": "2026-03-15"})
    assert "1 atendimento encontrado" in html


# RF09
def test_rf09_filtro_por_tipo(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"tipo": "doacao_racao"})
    assert "Morro do Boi" in html
    assert "Bairro Morretes" in html
    assert "Centro" not in html


# RF10: pedaço do nome, sem diferenciar maiúsculas
def test_rf10_filtro_por_local(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"local": "MORR"})
    assert "Morro do Boi" in html
    assert "Bairro Morretes" in html
    assert "Centro" not in html


def test_filtros_combinados(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"inicio": "2026-05-01", "fim": "2026-12-31", "tipo": "doacao_racao", "local": "morr"})
    assert "1 atendimento encontrado" in html
    assert "Bairro Morretes" in html
    assert "Morro do Boi" not in html


# UC04 3b: início depois do fim avisa e não aplica o período
def test_periodo_invertido_avisa(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"inicio": "2026-12-01", "fim": "2026-01-01"})
    assert "A data inicial é depois da data final" in html
    assert "3 atendimentos encontrados" in html


# UC04 4a: nenhum resultado com os filtros
def test_nenhum_resultado(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"local": "lugar que nao existe"})
    assert "Nenhum atendimento encontrado" in html


# UC04 2a: sistema ainda sem nenhum atendimento
def test_sem_nenhum_registro(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {})
    assert "Ainda não há atendimentos registrados" in html


# O "%" digitado no filtro é texto comum, não curinga
def test_filtro_local_com_porcentagem(cliente):
    criar_exemplos()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {"local": "%"})
    assert "Nenhum atendimento encontrado" in html


def test_lista_grande_e_limitada_com_aviso(cliente):
    voluntaria = buscar("vol@teste.com")
    for numero in range(205):
        db.session.add(Atendimento(data=date(2026, 1, 1), tipo_de_acao="orientacao", local="L", voluntario_id=voluntaria.id))
    db.session.commit()

    entrar(cliente, "vol@teste.com", "senha-vol1")
    html = pagina(cliente, {})
    assert "205 atendimentos encontrados" in html
    assert "Mostrando só os 200 mais recentes" in html
    assert html.count('class="cartao"') == 200
