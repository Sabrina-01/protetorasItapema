# Módulo de Autenticação (RF05, RNF05, RNF08, RNF09)

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import LIMITE_TENTATIVAS, Voluntario, db

autenticacao = Blueprint("autenticacao", __name__)

TAMANHO_MINIMO_SENHA = 8


@autenticacao.route("/entrar", methods=["GET", "POST"])
def entrar():
    if current_user.is_authenticated:
        return redirect(url_for("inicio"))

    if request.method == "GET":
        return render_template("entrar.html")

    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")
    voluntario = Voluntario.query.filter_by(email=email).first()

    # UC01 2c: usuário inexistente ou inativo não entra
    if voluntario is None or not voluntario.ativo:
        flash("E-mail ou senha incorretos.", "erro")
        return render_template("entrar.html", email=email)

    # UC01 2b: quem já está bloqueado não entra nem com a senha certa
    if voluntario.bloqueado:
        flash("Seu acesso está bloqueado por excesso de tentativas. Procure a coordenação.", "erro")
        return render_template("entrar.html", email=email)

    if not voluntario.confere_senha(senha):
        voluntario.tentativas_erradas = voluntario.tentativas_erradas + 1
        if voluntario.tentativas_erradas >= LIMITE_TENTATIVAS:
            voluntario.bloqueado = True
            db.session.commit()
            flash("Senha incorreta pela 5ª vez. Seu acesso foi bloqueado. Procure a coordenação.", "erro")
            return render_template("entrar.html", email=email)
        db.session.commit()
        flash("E-mail ou senha incorretos.", "erro")
        return render_template("entrar.html", email=email)

    # Acertou: zera o contador, porque o bloqueio é só para erros seguidos
    voluntario.tentativas_erradas = 0
    db.session.commit()
    login_user(voluntario)
    return redirect(url_for("inicio"))


@autenticacao.route("/sair")
@login_required
def sair():
    logout_user()
    flash("Você saiu do sistema.", "sucesso")
    return redirect(url_for("autenticacao.entrar"))


@autenticacao.route("/minha-senha", methods=["GET", "POST"])
@login_required
def trocar_senha():
    if request.method == "GET":
        return render_template("trocar_senha.html")

    senha_atual = request.form.get("senha_atual", "")
    nova_senha = request.form.get("nova_senha", "")
    confirmacao = request.form.get("confirmacao", "")

    if not current_user.confere_senha(senha_atual):
        flash("A senha atual está errada.", "erro")
        return render_template("trocar_senha.html")
    if len(nova_senha) < TAMANHO_MINIMO_SENHA:
        flash("A nova senha precisa ter pelo menos 8 caracteres.", "erro")
        return render_template("trocar_senha.html")
    if nova_senha != confirmacao:
        flash("A confirmação não é igual à nova senha.", "erro")
        return render_template("trocar_senha.html")

    current_user.definir_senha(nova_senha)
    db.session.commit()
    flash("Senha alterada.", "sucesso")
    return redirect(url_for("inicio"))
