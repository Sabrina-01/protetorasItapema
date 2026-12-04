# Módulo de Relatórios (RF13, RF14, RF16, RF17; RN05 a RN07)

import io

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

import pdf
from models import TIPOS_DE_ACAO, Atendimento, RelatorioDeAtividades, agora, buscar_atendimentos, db, hoje
from rotas.consultas import ler_data
from rotas.voluntarios import exigir_coordenacao

relatorios = Blueprint("relatorios", __name__)


# Devolve (inicio, fim, mensagem de erro). Se a mensagem não for vazia, o período é inválido.
def ler_periodo(texto_inicio, texto_fim):
    inicio = ler_data(texto_inicio)
    fim = ler_data(texto_fim)
    if inicio is None or fim is None:
        return None, None, "Informe a data inicial e a data final."
    if inicio > fim:
        return None, None, "A data inicial é depois da data final."
    return inicio, fim, ""


# UC05 passos 3 e 4: busca os atendimentos do período (uma consulta só) e separa por tipo.
# Os totais saem da mesma lista da listagem, então sempre batem (RN05).
def montar_relatorio(inicio, fim):
    lista = buscar_atendimentos(inicio, fim, None, None).all()
    lista.reverse()  # no relatório a leitura é do mais antigo para o mais recente

    grupos = []
    for codigo, nome in TIPOS_DE_ACAO.items():
        do_tipo = []
        for atendimento in lista:
            if atendimento.tipo_de_acao == codigo:
                do_tipo.append(atendimento)
        grupos.append({"codigo": codigo, "nome": nome, "atendimentos": do_tipo})

    return {"inicio": inicio, "fim": fim, "grupos": grupos, "total": len(lista)}


def total_do_tipo(dados, codigo):
    for grupo in dados["grupos"]:
        if grupo["codigo"] == codigo:
            return len(grupo["atendimentos"])
    return 0


def consulta_publica_ligada():
    return current_app.config["CONSULTA_PUBLICA"]


@relatorios.route("/relatorios")
@login_required
def inicio():
    exigir_coordenacao()
    emitidos = RelatorioDeAtividades.query.order_by(RelatorioDeAtividades.data_emissao.desc()).all()
    totais_atuais = {r.id: montar_relatorio(r.periodo_inicio, r.periodo_fim) for r in emitidos}
    primeiro_dia_do_mes = hoje().replace(day=1)
    return render_template(
        "relatorios.html",
        emitidos=emitidos,
        totais_atuais=totais_atuais,
        inicio_sugerido=primeiro_dia_do_mes.isoformat(),
        fim_sugerido=hoje().isoformat(),
        publica_ligada=consulta_publica_ligada(),
        tipos_de_acao=TIPOS_DE_ACAO,
    )


# UC05 passo 5: pré-visualização na tela, antes de gerar o PDF
@relatorios.route("/relatorios/previa")
@login_required
def previa():
    exigir_coordenacao()
    inicio, fim, erro = ler_periodo(request.args.get("inicio", ""), request.args.get("fim", ""))
    if erro != "":
        flash(erro, "erro")
        return redirect(url_for("relatorios.inicio"))

    dados = montar_relatorio(inicio, fim)
    return render_template("relatorio_previa.html", dados=dados)


# UC05 passos 7 a 9: gera o PDF, registra a emissão e entrega o arquivo
@relatorios.route("/relatorios/emitir", methods=["POST"])
@login_required
def emitir():
    exigir_coordenacao()
    inicio, fim, erro = ler_periodo(request.form.get("inicio", ""), request.form.get("fim", ""))
    if erro != "":
        flash(erro, "erro")
        return redirect(url_for("relatorios.inicio"))

    # Os totais são calculados de novo agora, no momento da emissão
    dados = montar_relatorio(inicio, fim)

    # UC05 3a: sem atendimentos no período, não gera relatório
    if dados["total"] == 0:
        flash("Nenhum atendimento registrado nesse período. O relatório não foi gerado.", "erro")
        return redirect(url_for("relatorios.inicio"))

    relatorio = RelatorioDeAtividades(
        periodo_inicio=inicio,
        periodo_fim=fim,
        data_emissao=agora(),
        total_de_atendimentos=dados["total"],
        total_doacao_racao=total_do_tipo(dados, "doacao_racao"),
        total_recolhimento=total_do_tipo(dados, "recolhimento"),
        total_orientacao=total_do_tipo(dados, "orientacao"),
        total_fiscalizacao=total_do_tipo(dados, "fiscalizacao"),
        voluntario_id=current_user.id,
    )

    # Primeiro gera o PDF; a emissão só é registrada se o arquivo ficou pronto (UC05 7a)
    conteudo = pdf.gerar_pdf(dados, relatorio.data_emissao)
    db.session.add(relatorio)
    db.session.commit()

    nome_do_arquivo = "relatorio_" + inicio.isoformat() + "_a_" + fim.isoformat() + ".pdf"
    return send_file(io.BytesIO(conteudo), mimetype="application/pdf", as_attachment=True, download_name=nome_do_arquivo)


# RF17 / RN07: a coordenação libera ou retira um relatório da consulta pública
@relatorios.route("/relatorios/<int:id>/publico", methods=["POST"])
@login_required
def mudar_publico(id):
    exigir_coordenacao()
    if not consulta_publica_ligada():
        abort(404)

    relatorio = db.get_or_404(RelatorioDeAtividades, id)
    relatorio.publico = not relatorio.publico
    db.session.commit()
    if relatorio.publico:
        flash("Relatório liberado para a consulta pública.", "sucesso")
    else:
        flash("Relatório retirado da consulta pública.", "sucesso")
    return redirect(url_for("relatorios.inicio"))


# RF17: única página sem login (RNF05). Mostra só os totais gravados: sem nomes, sem fotos,
# sem a listagem dos atendimentos (RN07).
@relatorios.route("/publico")
def publico():
    if not consulta_publica_ligada():
        abort(404)

    liberados = RelatorioDeAtividades.query.filter_by(publico=True).order_by(RelatorioDeAtividades.periodo_fim.desc()).all()
    totais_atuais = {r.id: montar_relatorio(r.periodo_inicio, r.periodo_fim) for r in liberados}
    return render_template("publico.html", relatorios=liberados, tipos=TIPOS_DE_ACAO, totais_atuais=totais_atuais)
