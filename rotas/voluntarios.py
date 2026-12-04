# Módulo de Voluntários (RF04, UC06). Só a coordenação usa estas telas.

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import Voluntario, db
from rotas.autenticacao import TAMANHO_MINIMO_SENHA

voluntarios = Blueprint("voluntarios", __name__)


def exigir_coordenacao():
    if not current_user.e_coordenacao():
        abort(403)


@voluntarios.route("/voluntarios")
@login_required
def listar():
    exigir_coordenacao()
    lista = Voluntario.query.order_by(Voluntario.nome).all()
    return render_template("voluntarios.html", voluntarios=lista)


@voluntarios.route("/voluntarios/novo", methods=["GET", "POST"])
@login_required
def novo():
    exigir_coordenacao()
    if request.method == "GET":
        return render_template("voluntario_novo.html", dados={})

    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")
    perfil = request.form.get("perfil", "voluntario")
    dados = {"nome": nome, "email": email, "perfil": perfil}

    if nome == "" or email == "":
        flash("Preencha o nome e o e-mail.", "erro")
        return render_template("voluntario_novo.html", dados=dados)
    if len(senha) < TAMANHO_MINIMO_SENHA:
        flash("A senha inicial precisa ter pelo menos 8 caracteres.", "erro")
        return render_template("voluntario_novo.html", dados=dados)
    if perfil != "voluntario" and perfil != "coordenacao":
        flash("Perfil inválido.", "erro")
        return render_template("voluntario_novo.html", dados=dados)
    if Voluntario.query.filter_by(email=email).first() is not None:
        flash("Já existe um voluntário com esse e-mail.", "erro")
        return render_template("voluntario_novo.html", dados=dados)

    voluntario = Voluntario(nome=nome, email=email, perfil=perfil)
    voluntario.definir_senha(senha)
    db.session.add(voluntario)
    db.session.commit()
    flash("Voluntário " + nome + " cadastrado.", "sucesso")
    return redirect(url_for("voluntarios.listar"))


# Não existe exclusão de voluntário: apagar quebraria a autoria dos atendimentos (RN04).
# Quem sai da associação é inativado.
@voluntarios.route("/voluntarios/<int:id>/ativo", methods=["POST"])
@login_required
def ativar_ou_inativar(id):
    exigir_coordenacao()
    voluntario = db.get_or_404(Voluntario, id)
    if voluntario.id == current_user.id:
        flash("Você não pode inativar o seu próprio acesso.", "erro")
        return redirect(url_for("voluntarios.listar"))

    voluntario.ativo = not voluntario.ativo
    db.session.commit()
    if voluntario.ativo:
        flash(voluntario.nome + " foi reativado.", "sucesso")
    else:
        flash(voluntario.nome + " foi inativado e não consegue mais entrar.", "sucesso")
    return redirect(url_for("voluntarios.listar"))


@voluntarios.route("/voluntarios/<int:id>/desbloquear", methods=["POST"])
@login_required
def desbloquear(id):
    exigir_coordenacao()
    voluntario = db.get_or_404(Voluntario, id)
    voluntario.bloqueado = False
    voluntario.tentativas_erradas = 0
    db.session.commit()
    flash(voluntario.nome + " foi desbloqueado.", "sucesso")
    return redirect(url_for("voluntarios.listar"))


# Para quem esqueceu a senha: a coordenação define uma nova
@voluntarios.route("/voluntarios/<int:id>/senha", methods=["POST"])
@login_required
def redefinir_senha(id):
    exigir_coordenacao()
    voluntario = db.get_or_404(Voluntario, id)
    nova_senha = request.form.get("nova_senha", "")
    if len(nova_senha) < TAMANHO_MINIMO_SENHA:
        flash("A nova senha precisa ter pelo menos 8 caracteres.", "erro")
        return redirect(url_for("voluntarios.listar"))

    voluntario.definir_senha(nova_senha)
    db.session.commit()
    flash("Nova senha definida para " + voluntario.nome + ".", "sucesso")
    return redirect(url_for("voluntarios.listar"))
