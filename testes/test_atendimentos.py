import io
import os
from datetime import timedelta

from sqlalchemy.exc import SQLAlchemyError

from app import app
from conftest import TOKEN, buscar, entrar
from models import Atendimento, Evidencia, db, hoje

# Conteúdo que começa como PNG/JPG de verdade (só a assinatura importa para a validação)
CONTEUDO_PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
CONTEUDO_JPG = b"\xff\xd8\xff\xe0" + b"0" * 100


def atendimento_completo():
    return {
        "data": hoje().isoformat(),
        "tipo_de_acao": "doacao_racao",
        "local": "Comunidade de exemplo",
        "animal_ou_familia": "Família de exemplo",
        "observacao": "Entrega de 10 kg",
        "token_csrf": TOKEN,
    }


def com_foto(dados, conteudo, nome):
    dados["foto"] = (io.BytesIO(conteudo), nome)
    return dados


def total_de_atendimentos():
    return Atendimento.query.count()


def test_registro_completo_e_salvo(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    resposta = cliente.post("/atendimentos/novo", data=atendimento_completo())
    assert resposta.status_code == 302
    assert total_de_atendimentos() == 1


# RN03: sem data, sem tipo ou sem local, nada é salvo
def test_rn03_campo_obrigatorio_faltando_nao_salva(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    for campo in ["data", "tipo_de_acao", "local"]:
        dados = atendimento_completo()
        dados[campo] = ""
        resposta = cliente.post("/atendimentos/novo", data=dados)
        assert "Preencha" in resposta.get_data(as_text=True)
    assert total_de_atendimentos() == 0


# RN03: animal ou família e observação são opcionais
def test_rn03_campos_opcionais_podem_ficar_vazios(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = atendimento_completo()
    dados["animal_ou_familia"] = ""
    dados["observacao"] = ""
    cliente.post("/atendimentos/novo", data=dados)
    assert total_de_atendimentos() == 1


# RN02: tipo de ação fora dos quatro é recusado
def test_rn02_tipo_invalido_nao_salva(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = atendimento_completo()
    dados["tipo_de_acao"] = "adocao"
    cliente.post("/atendimentos/novo", data=dados)
    assert total_de_atendimentos() == 0


def test_data_futura_e_recusada(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = atendimento_completo()
    dados["data"] = (hoje() + timedelta(days=1)).isoformat()
    resposta = cliente.post("/atendimentos/novo", data=dados)
    assert "não pode ser no futuro" in resposta.get_data(as_text=True)
    assert total_de_atendimentos() == 0


# RF06 / RN01: o responsável é quem está logado, mesmo que o formulário tente mandar outro
def test_rf06_atendimento_fica_com_quem_registrou(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = atendimento_completo()
    dados["voluntario_id"] = str(buscar("coord@teste.com").id)
    cliente.post("/atendimentos/novo", data=dados)
    atendimento = Atendimento.query.first()
    assert atendimento.voluntario.email == "vol@teste.com"


# RNF06: o registro nunca é apagado; a coordenação pode corrigir e restaurar.
def test_rnf06_nao_existe_exclusao_e_edicao_e_protegida(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=atendimento_completo())
    id_atendimento = Atendimento.query.first().id
    assert cliente.get(f"/atendimentos/{id_atendimento}/editar").status_code == 403
    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    assert cliente.get(f"/atendimentos/{id_atendimento}/editar").status_code == 200
    assert cliente.delete("/atendimentos/" + str(id_atendimento)).status_code == 405
    assert cliente.post("/atendimentos/" + str(id_atendimento) + "/excluir", data={"token_csrf": TOKEN}).status_code == 404
    assert total_de_atendimentos() == 1


def test_rnf11_foto_jpg_e_png_aceitas_com_nome_gerado(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "minha foto.png"))
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_JPG, "IMG_0001.jpg"))

    nomes = [evidencia.arquivo for evidencia in Evidencia.query.all()]
    assert len(nomes) == 2
    assert "minha foto.png" not in nomes
    assert "IMG_0001.jpg" not in nomes
    for nome in nomes:
        assert os.path.exists(os.path.join(app.config["PASTA_UPLOADS"], nome))


# RNF11: arquivo que não é JPG nem PNG é recusado, mesmo com a extensão .jpg
def test_rnf11_arquivo_invalido_e_recusado(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    dados = com_foto(atendimento_completo(), b"isto e um texto, nao uma foto", "falsa.jpg")
    resposta = cliente.post("/atendimentos/novo", data=dados)
    assert "precisa ser JPG ou PNG" in resposta.get_data(as_text=True)
    assert total_de_atendimentos() == 0
    assert os.listdir(app.config["PASTA_UPLOADS"]) == []


# RNF11: foto com mais de 5 MB é recusada
def test_rnf11_arquivo_acima_de_5mb_e_recusado(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    grande = b"\xff\xd8\xff\xe0" + b"0" * (5 * 1024 * 1024)
    resposta = cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), grande, "grande.jpg"))
    assert "limite é 5 MB" in resposta.get_data(as_text=True)
    assert total_de_atendimentos() == 0
    assert os.listdir(app.config["PASTA_UPLOADS"]) == []


def test_coordenacao_pode_substituir_foto_no_atendimento(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia_antiga = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho_antigo = os.path.join(app.config["PASTA_UPLOADS"], evidencia_antiga.arquivo)
    assert os.path.exists(caminho_antigo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = atendimento_completo()
    dados["local"] = "Local corrigido"
    dados["legenda"] = "Foto atualizada"
    cliente.post(
        f"/atendimentos/{atendimento.id}/editar",
        data=com_foto(dados, CONTEUDO_JPG, "nova.jpg"),
        content_type="multipart/form-data",
    )

    atualizado = db.session.get(Atendimento, atendimento.id)
    evidencias = Evidencia.query.filter_by(atendimento_id=atendimento.id).all()
    assert atualizado.local == "Local corrigido"
    assert len(evidencias) == 1
    assert evidencias[0].legenda == "Foto atualizada"
    assert os.path.exists(os.path.join(app.config["PASTA_UPLOADS"], evidencias[0].arquivo))
    assert not os.path.exists(caminho_antigo)


def test_coordenacao_pode_remover_foto_sem_enviar_outra(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = atendimento_completo()
    dados["remover_evidencias"] = str(evidencia.id)
    cliente.post(
        f"/atendimentos/{atendimento.id}/editar",
        data=dados,
        content_type="multipart/form-data",
    )
    assert Evidencia.query.filter_by(atendimento_id=atendimento.id).count() == 0
    assert not os.path.exists(caminho)


def test_edicao_recusa_foto_invalida_sem_apagar_foto_atual(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = com_foto(atendimento_completo(), b"arquivo invalido", "falsa.jpg")
    resposta = cliente.post(
        f"/atendimentos/{atendimento.id}/editar",
        data=dados,
        content_type="multipart/form-data",
    )
    assert "precisa ser JPG ou PNG" in resposta.get_data(as_text=True)
    assert Evidencia.query.filter_by(atendimento_id=atendimento.id).count() == 1
    assert os.path.exists(caminho)


def test_coordenacao_pode_substituir_foto_no_atendimento(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia_antiga = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho_antigo = os.path.join(app.config["PASTA_UPLOADS"], evidencia_antiga.arquivo)
    assert os.path.exists(caminho_antigo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = atendimento_completo()
    dados["local"] = "Local corrigido"
    dados["legenda"] = "Foto atualizada"
    cliente.post(f"/atendimentos/{atendimento.id}/editar", data=com_foto(dados, CONTEUDO_JPG, "nova.jpg"), content_type="multipart/form-data")

    atualizado = db.session.get(Atendimento, atendimento.id)
    evidencias = Evidencia.query.filter_by(atendimento_id=atendimento.id).all()
    assert atualizado.local == "Local corrigido"
    assert len(evidencias) == 1
    assert evidencias[0].legenda == "Foto atualizada"
    assert os.path.exists(os.path.join(app.config["PASTA_UPLOADS"], evidencias[0].arquivo))
    assert not os.path.exists(caminho_antigo)


def test_coordenacao_pode_remover_foto_sem_enviar_outra(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = atendimento_completo()
    dados["remover_evidencias"] = str(evidencia.id)
    cliente.post(f"/atendimentos/{atendimento.id}/editar", data=dados, content_type="multipart/form-data")
    assert Evidencia.query.filter_by(atendimento_id=atendimento.id).count() == 0
    assert not os.path.exists(caminho)


def test_edicao_recusa_foto_invalida_sem_apagar_foto_atual(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "antiga.png"))
    atendimento = Atendimento.query.first()
    evidencia = Evidencia.query.filter_by(atendimento_id=atendimento.id).first()
    caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)

    cliente.get("/sair")
    entrar(cliente, "coord@teste.com", "senha-coord")
    dados = com_foto(atendimento_completo(), b"arquivo invalido", "falsa.jpg")
    resposta = cliente.post(f"/atendimentos/{atendimento.id}/editar", data=dados, content_type="multipart/form-data")
    assert "precisa ser JPG ou PNG" in resposta.get_data(as_text=True)
    assert Evidencia.query.filter_by(atendimento_id=atendimento.id).count() == 1
    assert os.path.exists(caminho)



# RNF12: nenhuma tabela tem campo de CPF, telefone ou endereço
def test_rnf12_sem_campos_de_dados_pessoais(cliente):
    proibidos = ["cpf", "telefone", "celular", "endereco", "rua", "cep"]
    for tabela in db.metadata.tables.values():
        for coluna in tabela.columns:
            for palavra in proibidos:
                assert palavra not in coluna.name.lower()


# RNF05: a foto não abre para quem não entrou no sistema
def test_foto_sem_login_e_negada(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "foto.png"))
    nome = Evidencia.query.first().arquivo
    assert cliente.get("/fotos/" + nome).status_code == 200

    cliente.get("/sair")
    resposta = cliente.get("/fotos/" + nome)
    assert resposta.status_code == 302
    assert "/entrar" in resposta.headers["Location"]


# UC02 7a: se o banco falhar, aparece mensagem própria, nada é salvo e o que foi digitado volta no formulário
def test_uc02_7a_falha_ao_gravar_mantem_dados(cliente, monkeypatch):
    entrar(cliente, "vol@teste.com", "senha-vol1")

    def commit_que_falha():
        raise SQLAlchemyError("falha simulada do banco")

    monkeypatch.setattr(db.session, "commit", commit_que_falha)
    dados = com_foto(atendimento_completo(), CONTEUDO_PNG, "foto.png")
    resposta = cliente.post("/atendimentos/novo", data=dados)
    monkeypatch.undo()

    html = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "Não foi possível gravar o atendimento" in html
    assert "Escolha a foto outra vez" in html
    assert 'value="Comunidade de exemplo"' in html
    assert 'value="Família de exemplo"' in html
    assert "Entrega de 10 kg" in html
    assert total_de_atendimentos() == 0
    assert os.listdir(app.config["PASTA_UPLOADS"]) == []


# Num servidor novo a pasta de fotos pode não existir; a foto é salva mesmo assim
def test_foto_salva_mesmo_sem_a_pasta_uploads(cliente):
    pasta_original = app.config["PASTA_UPLOADS"]
    app.config["PASTA_UPLOADS"] = os.path.join(pasta_original, "pasta_que_nao_existe")
    entrar(cliente, "vol@teste.com", "senha-vol1")
    cliente.post("/atendimentos/novo", data=com_foto(atendimento_completo(), CONTEUDO_PNG, "foto.png"))
    assert len(os.listdir(app.config["PASTA_UPLOADS"])) == 1
    app.config["PASTA_UPLOADS"] = pasta_original


def test_foto_nao_sai_da_pasta_de_uploads(cliente):
    entrar(cliente, "vol@teste.com", "senha-vol1")
    assert cliente.get("/fotos/..%2Fapp.py").status_code == 404

