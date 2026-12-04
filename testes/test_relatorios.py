import io
from datetime import date

from pypdf import PdfReader

from app import app
from conftest import TOKEN, entrar
from models import RelatorioDeAtividades, db
from test_consultas import criar_atendimento

PERIODO = {"inicio": "2026-03-01", "fim": "2026-03-31", "token_csrf": TOKEN}


# Março: 2 doações, 1 recolhimento, 0 orientações, 1 fiscalização. Fora de março: 2 atendimentos.
def criar_exemplos_de_marco():
    criar_atendimento(date(2026, 3, 1), "doacao_racao", "Comunidade Inicio do Mes", "vol@teste.com")
    criar_atendimento(date(2026, 3, 10), "doacao_racao", "Comunidade Meio do Mes", "coord@teste.com")
    criar_atendimento(date(2026, 3, 20), "recolhimento", "Praia Central", "vol@teste.com")
    criar_atendimento(date(2026, 3, 31), "fiscalizacao", "Bairro Fim do Mes", "vol@teste.com")
    criar_atendimento(date(2026, 2, 28), "doacao_racao", "Fevereiro Fora", "vol@teste.com")
    criar_atendimento(date(2026, 4, 1), "recolhimento", "Abril Fora", "vol@teste.com")


def texto_do_pdf(resposta):
    leitor = PdfReader(io.BytesIO(resposta.data))
    texto = ""
    for pagina in leitor.pages:
        texto = texto + pagina.extract_text() + "\n"
    return texto


def test_rnf05_relatorios_sem_login_negados(cliente):
    assert cliente.get("/relatorios").status_code == 302
    assert cliente.get("/relatorios/previa", query_string=PERIODO).status_code == 302
    assert cliente.post("/relatorios/emitir", data=PERIODO).status_code == 302


# Só a coordenação gera relatório
def test_voluntario_comum_recebe_403(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "vol@teste.com", "senha-vol1")
    assert cliente.get("/relatorios").status_code == 403
    assert cliente.get("/relatorios/previa", query_string=PERIODO).status_code == 403
    assert cliente.post("/relatorios/emitir", data=PERIODO).status_code == 403
    assert RelatorioDeAtividades.query.count() == 0


# RN05: os totais gravados batem exatamente com os atendimentos do período (pontas incluídas)
def test_rn05_totais_iguais_aos_atendimentos_do_periodo(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    resposta = cliente.post("/relatorios/emitir", data=PERIODO)
    assert resposta.status_code == 200

    relatorio = RelatorioDeAtividades.query.one()
    assert relatorio.periodo_inicio == date(2026, 3, 1)
    assert relatorio.periodo_fim == date(2026, 3, 31)
    assert relatorio.total_doacao_racao == 2
    assert relatorio.total_recolhimento == 1
    assert relatorio.total_orientacao == 0
    assert relatorio.total_fiscalizacao == 1
    assert relatorio.total_de_atendimentos == 4
    soma = relatorio.total_doacao_racao + relatorio.total_recolhimento + relatorio.total_orientacao + relatorio.total_fiscalizacao
    assert soma == relatorio.total_de_atendimentos
    assert relatorio.voluntario.email == "coord@teste.com"


# Atendimento retroativo registrado depois não muda o relatório já emitido
def test_atendimento_retroativo_nao_altera_relatorio_emitido(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    cliente.post("/relatorios/emitir", data=PERIODO)

    criar_atendimento(date(2026, 3, 15), "orientacao", "Registrado Depois", "vol@teste.com")

    antigo = RelatorioDeAtividades.query.one()
    assert antigo.total_orientacao == 0
    assert antigo.total_de_atendimentos == 4

    # Uma nova emissão já conta o atendimento novo, e a antiga continua igual
    cliente.post("/relatorios/emitir", data=PERIODO)
    emitidos = RelatorioDeAtividades.query.order_by(RelatorioDeAtividades.id).all()
    assert emitidos[0].total_de_atendimentos == 4
    assert emitidos[1].total_de_atendimentos == 5
    assert emitidos[1].total_orientacao == 1


# RF16 / RN06: o PDF abre e traz período, emissão, totais e a listagem agrupada, sem dados pessoais
def test_rf16_pdf_gerado_com_conteudo_correto(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    resposta = cliente.post("/relatorios/emitir", data=PERIODO)

    assert resposta.mimetype == "application/pdf"
    assert resposta.data.startswith(b"%PDF")
    assert "relatorio_2026-03-01_a_2026-03-31.pdf" in resposta.headers["Content-Disposition"]

    texto = texto_do_pdf(resposta)
    assert "Relatório de Atividades" in texto
    assert "Período: 01/03/2026 a 31/03/2026" in texto
    assert "Emitido em" in texto
    assert "Doação de ração (2)" in texto
    assert "Recolhimento de animal (1)" in texto
    assert "Orientação a tutor (0)" in texto
    assert "Acompanhamento de fiscalização (1)" in texto
    assert "Nenhum atendimento deste tipo no período." in texto

    # Todos os atendimentos de março aparecem; os de fora do período não
    for local in ["Comunidade Inicio do Mes", "Comunidade Meio do Mes", "Praia Central", "Bairro Fim do Mes"]:
        assert local in texto
    assert "Fevereiro Fora" not in texto
    assert "Abril Fora" not in texto

    # Agrupado por tipo: as doações vêm antes do recolhimento, que vem antes da fiscalização
    assert texto.index("Comunidade Meio do Mes") < texto.index("Praia Central") < texto.index("Bairro Fim do Mes")

    # Sem nome de voluntário
    assert "Voluntária Teste" not in texto
    assert "Coordenação Teste" not in texto


def test_previa_mostra_totais_antes_de_emitir(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    html = cliente.get("/relatorios/previa", query_string=PERIODO).get_data(as_text=True)
    assert "Total: 4" in html
    assert "Confirmar e gerar PDF" in html
    # A prévia não registra emissão (UC05: só a confirmação registra)
    assert RelatorioDeAtividades.query.count() == 0


# UC05 2a: período inválido
def test_periodo_invalido(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")

    invertido = {"inicio": "2026-03-31", "fim": "2026-03-01", "token_csrf": TOKEN}
    resposta = cliente.get("/relatorios/previa", query_string=invertido, follow_redirects=True)
    assert "A data inicial é depois da data final" in resposta.get_data(as_text=True)
    resposta = cliente.post("/relatorios/emitir", data=invertido, follow_redirects=True)
    assert "A data inicial é depois da data final" in resposta.get_data(as_text=True)

    sem_data = {"inicio": "", "fim": "2026-03-01", "token_csrf": TOKEN}
    resposta = cliente.post("/relatorios/emitir", data=sem_data, follow_redirects=True)
    assert "Informe a data inicial e a data final" in resposta.get_data(as_text=True)

    assert RelatorioDeAtividades.query.count() == 0


# UC05 3a: período sem atendimentos não gera relatório
def test_periodo_sem_atendimentos(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    vazio = {"inicio": "2025-01-01", "fim": "2025-01-31", "token_csrf": TOKEN}

    html = cliente.get("/relatorios/previa", query_string=vazio).get_data(as_text=True)
    assert "Nenhum atendimento registrado nesse período" in html
    assert "Confirmar e gerar PDF" not in html

    resposta = cliente.post("/relatorios/emitir", data=vazio, follow_redirects=True)
    assert "O relatório não foi gerado" in resposta.get_data(as_text=True)
    assert RelatorioDeAtividades.query.count() == 0


# RF17 desligado (padrão): página pública e liberação não existem
def test_rf17_desligado_devolve_404(cliente):
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    cliente.post("/relatorios/emitir", data=PERIODO)
    id_relatorio = RelatorioDeAtividades.query.one().id

    assert cliente.post("/relatorios/" + str(id_relatorio) + "/publico", data={"token_csrf": TOKEN}).status_code == 404
    cliente.get("/sair")
    assert cliente.get("/publico").status_code == 404


# RF17 ligado: só os liberados aparecem, sem login, e sem dados pessoais (RN07)
def test_rf17_ligado_mostra_so_liberados_sem_dados_pessoais(cliente):
    app.config["CONSULTA_PUBLICA"] = True
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    cliente.post("/relatorios/emitir", data=PERIODO)
    cliente.post("/relatorios/emitir", data={"inicio": "2026-02-01", "fim": "2026-02-28", "token_csrf": TOKEN})
    marco = RelatorioDeAtividades.query.filter_by(periodo_inicio=date(2026, 3, 1)).one()
    cliente.post("/relatorios/" + str(marco.id) + "/publico", data={"token_csrf": TOKEN})
    assert db.session.get(RelatorioDeAtividades, marco.id).publico is True

    cliente.get("/sair")
    resposta = cliente.get("/publico")
    assert resposta.status_code == 200
    html = resposta.get_data(as_text=True)

    assert "01/03/2026 a 31/03/2026" in html
    assert "Total: 4" in html
    assert "01/02/2026" not in html  # fevereiro não foi liberado

    for proibido in ["Voluntária Teste", "Coordenação Teste", "coord@teste.com", "Praia Central", "Exemplo", "/fotos/"]:
        assert proibido not in html


def test_rf17_liberacao_so_pela_coordenacao(cliente):
    app.config["CONSULTA_PUBLICA"] = True
    criar_exemplos_de_marco()
    entrar(cliente, "coord@teste.com", "senha-coord")
    cliente.post("/relatorios/emitir", data=PERIODO)
    id_relatorio = RelatorioDeAtividades.query.one().id
    cliente.get("/sair")

    entrar(cliente, "vol@teste.com", "senha-vol1")
    resposta = cliente.post("/relatorios/" + str(id_relatorio) + "/publico", data={"token_csrf": TOKEN})
    assert resposta.status_code == 403
    assert db.session.get(RelatorioDeAtividades, id_relatorio).publico is False
