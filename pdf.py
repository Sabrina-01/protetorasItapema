# Gerador de PDF (RF16): transforma o relatório montado em arquivo PDF, com o ReportLab

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Mesmas cores da identidade visual da M1 e da M2
TEXTO = colors.HexColor("#111214")
SECUNDARIO = colors.HexColor("#70737A")
BLOCO = colors.HexColor("#F1F1EF")
LINHA = colors.HexColor("#D2D3D6")

TITULO = ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=TEXTO)
SUBTITULO = ParagraphStyle("subtitulo", fontName="Helvetica", fontSize=10, leading=14, textColor=SECUNDARIO)
SECAO = ParagraphStyle("secao", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=TEXTO, spaceBefore=12)
NORMAL = ParagraphStyle("normal", fontName="Helvetica", fontSize=9, leading=12, textColor=TEXTO)
NEGRITO = ParagraphStyle("negrito", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=TEXTO)


def formatar_data(data):
    return data.strftime("%d/%m/%Y")


# Paragraph entende algumas marcações, então o texto digitado passa por escape
def texto(conteudo, estilo):
    return Paragraph(escape(conteudo), estilo)


# O Paragraph quebra linha, mas é lento: com 3000 atendimentos o PDF levava quase 2 s
# e passava da meta do RNF10 com 10 usuários. Texto curto, que cabe na coluna, vai como
# texto simples (bem mais rápido); só o texto longo usa Paragraph para quebrar a linha.
def celula(conteudo, cabe_na_coluna):
    if len(conteudo) <= cabe_na_coluna:
        return conteudo
    return texto(conteudo, NORMAL)


def estilo_da_tabela():
    return TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), TEXTO),
        ("BACKGROUND", (0, 0), (-1, 0), BLOCO),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINHA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])


def numerar_pagina(canvas, documento):
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(SECUNDARIO)
    canvas.drawString(2 * cm, 1.2 * cm, "Associação Protetoras em Ação - Relatório de Atividades")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, "Página " + str(documento.page))


# dados vem de montar_relatorio() em rotas/relatorios.py
def gerar_pdf(dados, data_emissao):
    arquivo = io.BytesIO()
    documento = SimpleDocTemplate(
        arquivo,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title="Relatório de Atividades",
    )
    partes = []

    partes.append(texto("Relatório de Atividades", TITULO))
    partes.append(texto("Associação Protetoras em Ação - Itapema/SC", SUBTITULO))
    partes.append(Spacer(1, 8))
    periodo = "Período: " + formatar_data(dados["inicio"]) + " a " + formatar_data(dados["fim"])
    partes.append(texto(periodo, NEGRITO))
    emissao = "Emitido em " + data_emissao.strftime("%d/%m/%Y às %H:%M") + " (horário de Brasília)"
    partes.append(texto(emissao, NORMAL))

    # RF14: total de cada tipo de ação
    partes.append(texto("Totais por tipo de ação", SECAO))
    linhas = [[texto("Tipo de ação", NEGRITO), texto("Atendimentos", NEGRITO)]]
    for grupo in dados["grupos"]:
        linhas.append([texto(grupo["nome"], NORMAL), texto(str(len(grupo["atendimentos"])), NORMAL)])
    linhas.append([texto("Total", NEGRITO), texto(str(dados["total"]), NEGRITO)])
    tabela = Table(linhas, colWidths=[12 * cm, 5 * cm])
    tabela.setStyle(estilo_da_tabela())
    partes.append(tabela)

    # RN06: listagem agrupada por tipo de ação
    for grupo in dados["grupos"]:
        partes.append(texto(grupo["nome"] + " (" + str(len(grupo["atendimentos"])) + ")", SECAO))
        if len(grupo["atendimentos"]) == 0:
            partes.append(texto("Nenhum atendimento deste tipo no período.", NORMAL))
            continue

        linhas = [[texto("Data", NEGRITO), texto("Local", NEGRITO), texto("Animal ou família atendida", NEGRITO)]]
        for atendimento in grupo["atendimentos"]:
            # Quantos caracteres cabem em cada coluna, com folga até para texto em maiúsculas
            linhas.append([
                formatar_data(atendimento.data),
                celula(atendimento.local, 25),
                celula(atendimento.animal_ou_familia or "-", 32),
            ])
        tabela = Table(linhas, colWidths=[2.5 * cm, 6.5 * cm, 8 * cm], repeatRows=1)
        tabela.setStyle(estilo_da_tabela())
        partes.append(tabela)

    documento.build(partes, onFirstPage=numerar_pagina, onLaterPages=numerar_pagina)
    return arquivo.getvalue()
