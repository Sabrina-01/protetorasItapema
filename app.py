import os
import secrets

import click
from flask import Flask, abort, render_template, request, session
from flask_login import LoginManager, login_required

from models import Voluntario, db, preparar_banco
from rotas.atendimentos import atendimentos
from rotas.autenticacao import autenticacao
from rotas.consultas import consultas
from rotas.relatorios import relatorios
from rotas.voluntarios import voluntarios

app = Flask(__name__)

# Em produção a chave e o banco vêm de variáveis de ambiente (ver README).
# Sem SECRET_KEY, usamos uma chave aleatória: funciona, mas todos saem do sistema
# a cada reinício. Nenhuma chave fica escrita no código.
chave = os.environ.get("SECRET_KEY")
if chave is None or chave == "":
    print("Aviso: SECRET_KEY não definida. Usando uma chave temporária.")
    chave = secrets.token_hex(32)
app.config["SECRET_KEY"] = chave
# Os caminhos partem da pasta do app.py, e não da pasta onde o comando foi executado:
# na hospedagem o site roda a partir de outra pasta.
os.makedirs(app.instance_path, exist_ok=True)
banco_padrao = "sqlite:///" + os.path.join(app.instance_path, "protetoras.db")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", banco_padrao)
# Um pouco acima de 5 MB: quem confere o limite exato da foto é o arquivos.py (RNF11)
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
app.config["PASTA_UPLOADS"] = os.path.join(app.root_path, "uploads")
# RF17: página pública (/publico), sem login, com os totais dos relatórios que a
# coordenação liberar. Só liga com CONSULTA_PUBLICA=1. Se a variável faltar ou tiver
# outro valor, fica desligada: é mais seguro esquecer ligada a menos do que a mais.
# Na publicação para a associação o valor recomendado é 1 (ver README).
app.config["CONSULTA_PUBLICA"] = os.environ.get("CONSULTA_PUBLICA") == "1"

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "autenticacao.entrar"
login_manager.login_message = "Entre com seu e-mail e senha para continuar."


@login_manager.user_loader
def carregar_usuario(id):
    voluntario = db.session.get(Voluntario, int(id))
    # Voluntário inativado perde o acesso na hora
    if voluntario is None or not voluntario.ativo:
        return None
    return voluntario


# Proteção CSRF feita à mão: todo formulário manda um token que só a sessão conhece
def token_csrf():
    if "token_csrf" not in session:
        session["token_csrf"] = secrets.token_hex(16)
    return session["token_csrf"]


app.jinja_env.globals["token_csrf"] = token_csrf


@app.before_request
def conferir_token_csrf():
    if request.method == "POST":
        token = request.form.get("token_csrf")
        if not token or token != session.get("token_csrf"):
            abort(400)


app.register_blueprint(autenticacao)
app.register_blueprint(voluntarios)
app.register_blueprint(atendimentos)
app.register_blueprint(consultas)
app.register_blueprint(relatorios)


@app.route("/")
@login_required
def inicio():
    return render_template("inicio.html")


@app.errorhandler(403)
def erro_403(erro):
    return render_template("erro.html", mensagem="Esta parte do sistema é só para a coordenação."), 403


@app.errorhandler(404)
def erro_404(erro):
    return render_template("erro.html", mensagem="Página não encontrada."), 404


@app.errorhandler(400)
def erro_400(erro):
    return render_template("erro.html", mensagem="O formulário expirou. Volte e tente de novo."), 400


@app.errorhandler(413)
def erro_413(erro):
    return render_template("erro.html", mensagem="A foto é grande demais. O limite é 5 MB."), 413


@app.cli.command("criar-banco")
def criar_banco():
    preparar_banco()
    print("Banco criado.")


# Cria o primeiro acesso de coordenação (sem ele ninguém consegue cadastrar voluntários)
@app.cli.command("criar-coordenacao")
def criar_coordenacao():
    nome = click.prompt("Nome")
    email = click.prompt("E-mail").strip().lower()
    senha = click.prompt("Senha (mínimo 8 caracteres)", hide_input=True, confirmation_prompt=True)
    if len(senha) < 8:
        print("Senha curta demais. Nada foi criado.")
        return
    if Voluntario.query.filter_by(email=email).first() is not None:
        print("Já existe alguém com esse e-mail. Nada foi criado.")
        return

    coordenacao = Voluntario(nome=nome, email=email, perfil="coordenacao")
    coordenacao.definir_senha(senha)
    db.session.add(coordenacao)
    db.session.commit()
    print("Coordenação criada: " + email)


# Para o caso de a própria coordenação ficar bloqueada (RNF09)
@app.cli.command("desbloquear")
@click.argument("email")
def desbloquear(email):
    voluntario = Voluntario.query.filter_by(email=email.strip().lower()).first()
    if voluntario is None:
        print("Ninguém cadastrado com esse e-mail.")
        return
    voluntario.bloqueado = False
    voluntario.tentativas_erradas = 0
    db.session.commit()
    print("Acesso desbloqueado: " + voluntario.email)


if __name__ == "__main__":
    app.run(debug=True)

