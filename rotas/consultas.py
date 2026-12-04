# Módulo de Consultas (RF07 a RF10, RF15; RN04)
# Todo voluntário logado vê o histórico de todos: a autoria aparece em cada atendimento.

from datetime import datetime

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from models import TIPOS_DE_ACAO, Atendimento, buscar_atendimentos

consultas = Blueprint("consultas", __name__)

# Acima disso a lista fica pesada no celular; o voluntário usa os filtros
LIMITE_DA_LISTA = 200


def ler_data(texto):
    if texto == "":
        return None
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        return None


@consultas.route("/atendimentos")
@login_required
def historico():
    filtros = {
        "inicio": request.args.get("inicio", "").strip(),
        "fim": request.args.get("fim", "").strip(),
        "tipo": request.args.get("tipo", ""),
        "local": request.args.get("local", "").strip(),
    }
    erros = []

    inicio = ler_data(filtros["inicio"])
    fim = ler_data(filtros["fim"])
    if filtros["inicio"] != "" and inicio is None:
        erros.append("A data inicial não é válida.")
    if filtros["fim"] != "" and fim is None:
        erros.append("A data final não é válida.")

    # UC04 3b: período invertido. Avisa e não aplica o filtro de período.
    if inicio is not None and fim is not None and inicio > fim:
        erros.append("A data inicial é depois da data final. O filtro de período não foi aplicado.")
        inicio = None
        fim = None

    tipo = None
    if filtros["tipo"] in TIPOS_DE_ACAO:
        tipo = filtros["tipo"]

    local = None
    if filtros["local"] != "":
        local = filtros["local"]

    consulta = buscar_atendimentos(inicio, fim, tipo, local)
    total = consulta.count()
    lista = consulta.limit(LIMITE_DA_LISTA).all()

    usou_filtro = inicio is not None or fim is not None or tipo is not None or local is not None
    existe_algum = Atendimento.query.first() is not None

    return render_template(
        "historico.html",
        atendimentos=lista,
        total=total,
        limite=LIMITE_DA_LISTA,
        filtros=filtros,
        erros=erros,
        tipos=TIPOS_DE_ACAO,
        usou_filtro=usou_filtro,
        existe_algum=existe_algum,
    )
