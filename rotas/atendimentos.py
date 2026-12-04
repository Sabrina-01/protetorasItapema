# Módulo de Atendimentos. Registros não são excluídos; coordenação pode corrigir dados e fotos.

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

import arquivos
from models import TIPOS_DE_ACAO, Atendimento, Evidencia, db, hoje, agora
from rotas.voluntarios import exigir_coordenacao

atendimentos = Blueprint("atendimentos", __name__)


def mostrar_formulario(dados):
    return render_template("atendimento_novo.html", dados=dados, tipos=TIPOS_DE_ACAO, hoje=hoje().isoformat())


@atendimentos.route("/atendimentos/novo", methods=["GET", "POST"])
@login_required
def novo():
    if request.method == "GET":
        return mostrar_formulario({"data": hoje().isoformat()})

    dados = {
        "data": request.form.get("data", "").strip(),
        "tipo_de_acao": request.form.get("tipo_de_acao", ""),
        "local": request.form.get("local", "").strip(),
        "animal_ou_familia": request.form.get("animal_ou_familia", "").strip(),
        "observacao": request.form.get("observacao", "").strip(),
        "legenda": request.form.get("legenda", "").strip(),
    }

    # RN03: data, tipo de ação e local são obrigatórios (o voluntário vem do login)
    faltando = []
    if dados["data"] == "":
        faltando.append("data")
    if dados["tipo_de_acao"] == "":
        faltando.append("tipo de ação")
    if dados["local"] == "":
        faltando.append("local")
    if len(faltando) > 0:
        flash("Preencha: " + ", ".join(faltando) + ".", "erro")
        return mostrar_formulario(dados)

    # RN02: só um dos quatro tipos de ação
    if dados["tipo_de_acao"] not in TIPOS_DE_ACAO:
        flash("Escolha um dos quatro tipos de ação.", "erro")
        return mostrar_formulario(dados)

    try:
        data = datetime.strptime(dados["data"], "%Y-%m-%d").date()
    except ValueError:
        flash("A data não está num formato válido.", "erro")
        return mostrar_formulario(dados)

    if data > hoje():
        flash("A data do atendimento não pode ser no futuro.", "erro")
        return mostrar_formulario(dados)

    # RF11 / RNF11: a foto é opcional, mas se vier precisa ser JPG ou PNG de até 5 MB
    conteudo_da_foto = None
    foto = request.files.get("foto")
    if foto is not None and foto.filename != "":
        conteudo_da_foto = foto.read()
        erro = arquivos.validar_foto(conteudo_da_foto)
        if erro != "":
            flash(erro + " O atendimento ainda não foi salvo.", "erro")
            return mostrar_formulario(dados)

    atendimento = Atendimento(
        data=data,
        tipo_de_acao=dados["tipo_de_acao"],
        local=dados["local"][:120],
        animal_ou_familia=dados["animal_ou_familia"][:120],
        observacao=dados["observacao"][:2000],
        # RF06 / RN01: o responsável é sempre quem está logado, nunca um campo do formulário
        voluntario_id=current_user.id,
    )
    db.session.add(atendimento)

    nome_do_arquivo = ""
    if conteudo_da_foto is not None:
        nome_do_arquivo = arquivos.gravar_foto(conteudo_da_foto)
        evidencia = Evidencia(arquivo=nome_do_arquivo, legenda=dados["legenda"][:200], atendimento=atendimento)
        db.session.add(evidencia)

    # UC02 7a: se o banco falhar, avisa e devolve o formulário com o que foi digitado
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        mensagem = "Não foi possível gravar o atendimento. Nada foi salvo. Confira os dados e tente de novo."
        if nome_do_arquivo != "":
            arquivos.apagar_foto(nome_do_arquivo)
            mensagem = mensagem + " Escolha a foto outra vez."
        flash(mensagem, "erro")
        return mostrar_formulario(dados)

    flash("Atendimento registrado.", "sucesso")
    return redirect(url_for("atendimentos.ver", id=atendimento.id))


@atendimentos.route("/atendimentos/<int:id>")
@login_required
def ver(id):
    atendimento = db.get_or_404(Atendimento, id)
    return render_template("atendimento.html", atendimento=atendimento)


def ler_dados_formulario():
    dados = {
        "data": request.form.get("data", "").strip(),
        "tipo_de_acao": request.form.get("tipo_de_acao", ""),
        "local": request.form.get("local", "").strip(),
        "animal_ou_familia": request.form.get("animal_ou_familia", "").strip(),
        "observacao": request.form.get("observacao", "").strip(),
    }
    if not dados["data"] or not dados["tipo_de_acao"] or not dados["local"]:
        return None, "Preencha a data, o tipo de ação e o local."
    if dados["tipo_de_acao"] not in TIPOS_DE_ACAO:
        return None, "Escolha um dos quatro tipos de ação."
    try:
        data = datetime.strptime(dados["data"], "%Y-%m-%d").date()
    except ValueError:
        return None, "A data não está em um formato válido."
    if data > hoje():
        return None, "A data do atendimento não pode ser no futuro."
    dados["data_obj"] = data
    return dados, ""


@atendimentos.route("/atendimentos/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar(id):
    exigir_coordenacao()
    atendimento = db.get_or_404(Atendimento, id)
    if request.method == "GET":
        dados = {
            "data": atendimento.data.isoformat(), "tipo_de_acao": atendimento.tipo_de_acao,
            "local": atendimento.local, "animal_ou_familia": atendimento.animal_ou_familia or "",
            "observacao": atendimento.observacao or "",
        }
        return render_template("atendimento_editar.html", atendimento=atendimento, dados=dados, tipos=TIPOS_DE_ACAO, hoje=hoje().isoformat())
    dados, erro = ler_dados_formulario()
    if erro:
        flash(erro, "erro")
        dados = {k: request.form.get(k, "") for k in ("data", "tipo_de_acao", "local", "animal_ou_familia", "observacao")}
        return render_template("atendimento_editar.html", atendimento=atendimento, dados=dados, tipos=TIPOS_DE_ACAO, hoje=hoje().isoformat())
    # A foto é opcional. Se uma nova for enviada, substitui todas as fotos atuais.
    conteudo_foto = None
    foto_enviada = request.files.get("foto")
    if foto_enviada is not None and foto_enviada.filename != "":
        conteudo_foto = foto_enviada.read()
        erro_foto = arquivos.validar_foto(conteudo_foto)
        if erro_foto:
            flash(erro_foto + " As correções não foram salvas.", "erro")
            dados_form = {k: request.form.get(k, "") for k in ("data", "tipo_de_acao", "local", "animal_ou_familia", "observacao")}
            return render_template("atendimento_editar.html", atendimento=atendimento, dados=dados_form, tipos=TIPOS_DE_ACAO, hoje=hoje().isoformat())

    evidencias_removidas = []
    ids_remover = set(request.form.getlist("remover_evidencias"))
    if conteudo_foto is not None:
        evidencias_removidas = list(atendimento.evidencias)
    elif ids_remover:
        evidencias_removidas = [e for e in atendimento.evidencias if str(e.id) in ids_remover]

    novo_arquivo = ""
    if conteudo_foto is not None:
        novo_arquivo = arquivos.gravar_foto(conteudo_foto)

    atendimento.data = dados["data_obj"]
    atendimento.tipo_de_acao = dados["tipo_de_acao"]
    atendimento.local = dados["local"][:120]
    atendimento.animal_ou_familia = dados["animal_ou_familia"][:120]
    atendimento.observacao = dados["observacao"][:2000]
    nomes_arquivos_antigos = [evidencia.arquivo for evidencia in evidencias_removidas]
    for evidencia in evidencias_removidas:
        db.session.delete(evidencia)
    if novo_arquivo:
        db.session.add(Evidencia(
            arquivo=novo_arquivo,
            legenda=request.form.get("legenda", "").strip()[:200] or None,
            atendimento=atendimento,
        ))
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        if novo_arquivo:
            arquivos.apagar_foto(novo_arquivo)
        flash("Não foi possível salvar as correções. Tente novamente.", "erro")
        return redirect(url_for("atendimentos.editar", id=id))

    # Só remove os arquivos antigos depois que a alteração no banco foi confirmada.
    for nome_arquivo in nomes_arquivos_antigos:
        arquivos.apagar_foto(nome_arquivo)
    flash("Atendimento corrigido.", "sucesso")
    return redirect(url_for("atendimentos.ver", id=id))


# RNF05: a foto só abre para quem entrou no sistema
@atendimentos.route("/fotos/<nome>")
@login_required
def foto(nome):
    evidencia = Evidencia.query.filter_by(arquivo=nome).first_or_404()
    atendimento = evidencia.atendimento
    return arquivos.enviar_foto(nome)
