# Acesso a dados: classes do banco (modelo conceitual da M2, Figura 4)
# As rotas usam estas classes e funções; nenhuma rota escreve SQL.

from datetime import datetime, timedelta, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def preparar_banco():
    db.create_all()
    # Só no SQLite: modo WAL, para quem está lendo não travar quem está gravando
    # (sem isso, 10 relatórios ao mesmo tempo davam "database is locked").
    # A configuração fica gravada no arquivo do banco. O PostgreSQL já funciona assim.
    if db.engine.dialect.name == "sqlite":
        db.session.execute(text("PRAGMA journal_mode=WAL"))
        db.session.commit()

# RN02: os quatro tipos de ação praticados pela associação
TIPOS_DE_ACAO = {
    "doacao_racao": "Doação de ração",
    "recolhimento": "Recolhimento de animal",
    "orientacao": "Orientação a tutor",
    "fiscalizacao": "Acompanhamento de fiscalização",
}

LIMITE_TENTATIVAS = 5  # RNF09

# O servidor de hospedagem costuma usar o horário UTC. Usamos o horário de Brasília
# (UTC-3, sem horário de verão desde 2019) para a data de "hoje" não virar o dia
# seguinte depois das 21h.
FUSO_BRASILIA = timezone(timedelta(hours=-3))


def agora():
    return datetime.now(FUSO_BRASILIA).replace(tzinfo=None)


def hoje():
    return agora().date()


class Voluntario(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    # "voluntario" ou "coordenacao" (a coordenação herda tudo do voluntário)
    perfil = db.Column(db.String(20), nullable=False, default="voluntario")
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    tentativas_erradas = db.Column(db.Integer, nullable=False, default=0)
    bloqueado = db.Column(db.Boolean, nullable=False, default=False)

    atendimentos = db.relationship(
        "Atendimento",
        back_populates="voluntario",
        foreign_keys="Atendimento.voluntario_id",
    )

    def definir_senha(self, senha):
        # RNF08: a senha nunca é guardada, só o hash
        self.senha_hash = generate_password_hash(senha)

    def confere_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

    def e_coordenacao(self):
        return self.perfil == "coordenacao"


class Atendimento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.Date, nullable=False)
    tipo_de_acao = db.Column(db.String(30), nullable=False)
    local = db.Column(db.String(120), nullable=False)
    # Descrição livre, sem dados pessoais (RNF12): não existe campo de CPF, telefone ou endereço
    animal_ou_familia = db.Column(db.String(120))
    observacao = db.Column(db.Text)
    data_do_registro = db.Column(db.DateTime, nullable=False, default=agora)
    voluntario_id = db.Column(db.Integer, db.ForeignKey("voluntario.id"), nullable=False)
    voluntario = db.relationship("Voluntario", back_populates="atendimentos", foreign_keys=[voluntario_id])
    evidencias = db.relationship("Evidencia", back_populates="atendimento")

    def nome_do_tipo(self):
        return TIPOS_DE_ACAO.get(self.tipo_de_acao, self.tipo_de_acao)


# Consulta do histórico (RF07 a RF10). Cada filtro é opcional; None quer dizer "sem filtro".
# Quem ordena e filtra é o banco, não a tela (Quadro 19 da M2).
def buscar_atendimentos(inicio, fim, tipo, local):
    consulta = Atendimento.query
    if inicio is not None:
        consulta = consulta.filter(Atendimento.data >= inicio)
    if fim is not None:
        consulta = consulta.filter(Atendimento.data <= fim)
    if tipo is not None:
        consulta = consulta.filter(Atendimento.tipo_de_acao == tipo)
    if local is not None:
        # Procura o trecho sem diferenciar maiúsculas; autoescape faz "%" e "_" valerem como texto
        consulta = consulta.filter(Atendimento.local.icontains(local, autoescape=True))
    # Mais recente primeiro (UC04); no mesmo dia, o último registrado vem antes
    return consulta.order_by(Atendimento.data.desc(), Atendimento.data_do_registro.desc(), Atendimento.id.desc())


class Evidencia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # Só o nome do arquivo; a foto fica na pasta uploads (decisão D5 da M2)
    arquivo = db.Column(db.String(255), nullable=False)
    legenda = db.Column(db.String(200))
    data_do_anexo = db.Column(db.DateTime, nullable=False, default=agora)
    atendimento_id = db.Column(db.Integer, db.ForeignKey("atendimento.id"), nullable=False)

    atendimento = db.relationship("Atendimento", back_populates="evidencias")


class RelatorioDeAtividades(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    periodo_inicio = db.Column(db.Date, nullable=False)
    periodo_fim = db.Column(db.Date, nullable=False)
    data_emissao = db.Column(db.DateTime, nullable=False, default=agora)
    total_de_atendimentos = db.Column(db.Integer, nullable=False)
    # Extensão do modelo da M2: os totais por tipo ficam gravados na emissão,
    # para o relatório público (RN07) mostrar o mesmo número do PDF (RN05)
    total_doacao_racao = db.Column(db.Integer, nullable=False, default=0)
    total_recolhimento = db.Column(db.Integer, nullable=False, default=0)
    total_orientacao = db.Column(db.Integer, nullable=False, default=0)
    total_fiscalizacao = db.Column(db.Integer, nullable=False, default=0)
    publico = db.Column(db.Boolean, nullable=False, default=False)
    voluntario_id = db.Column(db.Integer, db.ForeignKey("voluntario.id"), nullable=False)

    voluntario = db.relationship("Voluntario")

    # Usado nas telas para mostrar os totais na mesma ordem de TIPOS_DE_ACAO
    def total_por_tipo(self, codigo):
        if codigo == "doacao_racao":
            return self.total_doacao_racao
        if codigo == "recolhimento":
            return self.total_recolhimento
        if codigo == "orientacao":
            return self.total_orientacao
        if codigo == "fiscalizacao":
            return self.total_fiscalizacao
        return 0
