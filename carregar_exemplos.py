# Carga de dados FICTÍCIOS para testar e demonstrar o sistema (nunca dados reais da associação).
# Tudo que este script cria é marcado com EXEMPLO e os e-mails terminam em @exemplo.org.
#
# Uso:
#   python carregar_exemplos.py            carrega os exemplos (se já existirem, não faz nada)
#   python carregar_exemplos.py --limpar   apaga só os registros de EXEMPLO
#
# O sistema não tem exclusão de atendimentos (RNF06). A limpeza existe só aqui,
# para tirar os dados de teste, e nunca toca em registro real.

import io
import os
import random
import sys
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont  # o Pillow já vem instalado junto com o ReportLab

import arquivos
from app import app
from models import Atendimento, Evidencia, RelatorioDeAtividades, Voluntario, db, hoje, preparar_banco

DOMINIO = "@exemplo.org"
SENHA_DOS_EXEMPLOS = "exemplo123"

VOLUNTARIOS = [
    ("EXEMPLO Coordenação", "coordenacao", "coordenacao"),
    ("EXEMPLO Ana", "ana", "voluntario"),
    ("EXEMPLO Bruno", "bruno", "voluntario"),
    ("EXEMPLO Carla", "carla", "voluntario"),
    ("EXEMPLO Diego", "diego", "voluntario"),
    ("EXEMPLO Elisa", "elisa", "voluntario"),
]

LOCAIS = [
    "Meia Praia",
    "Centro",
    "Morretes",
    "Ilhota",
    "Canto da Praia",
    "Várzea",
    "Casa Branca",
    "Taboleiro dos Oliveiras",
]

# A doação de ração aparece mais vezes, porque é mensal e para várias famílias
TIPOS_SORTEADOS = ["doacao_racao", "doacao_racao", "doacao_racao", "recolhimento", "orientacao", "fiscalizacao"]

ATENDIDOS = {
    "doacao_racao": ["EXEMPLO - família da comunidade", "EXEMPLO - grupo de famílias", "EXEMPLO - tutora idosa"],
    "recolhimento": ["EXEMPLO - cão de porte médio", "EXEMPLO - gata com filhotes", "EXEMPLO - cão idoso"],
    "orientacao": ["EXEMPLO - tutor de cão", "EXEMPLO - tutora de gatos"],
    "fiscalizacao": ["EXEMPLO - cão acorrentado", "EXEMPLO - animais em terreno baldio"],
}

CORES_DAS_FOTOS = [(163, 35, 48), (112, 115, 122), (210, 211, 214), (17, 18, 20)]


def ja_carregado():
    return Voluntario.query.filter(Voluntario.email.endswith(DOMINIO)).first() is not None


def criar_foto_de_exemplo(numero):
    imagem = Image.new("RGB", (640, 480), CORES_DAS_FOTOS[numero % len(CORES_DAS_FOTOS)])
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle((40, 190, 600, 290), fill=(255, 255, 255))
    fonte = ImageFont.load_default(size=40)
    desenho.text((60, 215), "FOTO DE EXEMPLO " + str(numero), fill=(0, 0, 0), font=fonte)
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    return saida.getvalue()


def carregar(quantidade=3000, fotos=150):
    preparar_banco()
    if ja_carregado():
        print("Os dados de exemplo já estão no banco. Nada foi feito.")
        return False

    # Sempre a mesma sequência "aleatória": a carga dá o mesmo resultado em qualquer computador
    sorteio = random.Random(2026)

    voluntarios = []
    for nome, usuario, perfil in VOLUNTARIOS:
        voluntario = Voluntario(nome=nome, email=usuario + DOMINIO, perfil=perfil)
        voluntario.definir_senha(SENHA_DOS_EXEMPLOS)
        db.session.add(voluntario)
        voluntarios.append(voluntario)
    db.session.flush()  # para os voluntários ganharem id

    ultimo_dia = hoje()
    primeiro_dia = ultimo_dia - timedelta(days=364)  # 12 meses, contando hoje

    for numero in range(quantidade):
        data = primeiro_dia + timedelta(days=sorteio.randint(0, 364))
        tipo = sorteio.choice(TIPOS_SORTEADOS)
        registro = datetime(data.year, data.month, data.day, sorteio.randint(8, 19), sorteio.randint(0, 59))
        atendimento = Atendimento(
            data=data,
            tipo_de_acao=tipo,
            local=sorteio.choice(LOCAIS),
            animal_ou_familia=sorteio.choice(ATENDIDOS[tipo]),
            observacao="Registro fictício gerado pelo script de carga.",
            data_do_registro=registro,
            voluntario_id=sorteio.choice(voluntarios).id,
        )
        db.session.add(atendimento)

        # Uma parte dos atendimentos ganha foto, como no uso real
        if numero < fotos:
            nome_do_arquivo = arquivos.gravar_foto(criar_foto_de_exemplo(numero))
            db.session.add(Evidencia(arquivo=nome_do_arquivo, legenda="Foto de exemplo", atendimento=atendimento))

    db.session.commit()
    print("Carregados: " + str(len(voluntarios)) + " voluntários, " + str(quantidade) + " atendimentos e " + str(fotos) + " fotos de EXEMPLO.")
    print("Período: " + primeiro_dia.strftime("%d/%m/%Y") + " a " + ultimo_dia.strftime("%d/%m/%Y"))
    print("Entre com coordenacao" + DOMINIO + " e a senha " + SENHA_DOS_EXEMPLOS)
    return True


def eh_exemplo(voluntario):
    return voluntario.email.endswith(DOMINIO) and voluntario.nome.startswith("EXEMPLO")


def limpar():
    exemplos = []
    for voluntario in Voluntario.query.all():
        if eh_exemplo(voluntario):
            exemplos.append(voluntario)

    apagados = 0
    for voluntario in exemplos:
        for atendimento in Atendimento.query.filter_by(voluntario_id=voluntario.id).all():
            # Só apaga o atendimento marcado como EXEMPLO
            if atendimento.animal_ou_familia is None or not atendimento.animal_ou_familia.startswith("EXEMPLO"):
                continue
            for evidencia in atendimento.evidencias:
                caminho = os.path.join(app.config["PASTA_UPLOADS"], evidencia.arquivo)
                if os.path.exists(caminho):
                    os.remove(caminho)
                db.session.delete(evidencia)
            db.session.delete(atendimento)
            apagados = apagados + 1

        for relatorio in RelatorioDeAtividades.query.filter_by(voluntario_id=voluntario.id).all():
            db.session.delete(relatorio)
    db.session.flush()

    for voluntario in exemplos:
        # Se alguém usou a conta de exemplo para registrar algo de verdade, a conta fica, inativada
        if Atendimento.query.filter_by(voluntario_id=voluntario.id).first() is not None:
            voluntario.ativo = False
            print("Aviso: " + voluntario.email + " tem atendimentos sem a marca EXEMPLO. A conta foi só inativada.")
        else:
            db.session.delete(voluntario)

    db.session.commit()
    print("Apagados " + str(apagados) + " atendimentos de EXEMPLO. Registros reais não foram tocados.")
    print("Atenção: relatórios emitidos por contas reais que incluíam exemplos continuam com os totais da época.")


if __name__ == "__main__":
    with app.app_context():
        if len(sys.argv) > 1 and sys.argv[1] == "--limpar":
            resposta = input("Apagar todos os registros de EXEMPLO? Digite SIM para confirmar: ")
            if resposta.strip() == "SIM":
                limpar()
            else:
                print("Nada foi apagado.")
        else:
            carregar()
