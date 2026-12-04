# Gestão de arquivos (RF11, RNF11): confere, grava e entrega as fotos dos atendimentos

import os
import uuid

from flask import current_app, send_from_directory

TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB

# Todo arquivo JPG ou PNG começa com estes bytes ("assinatura" do formato).
# Assim um .txt renomeado para .jpg é recusado.
ASSINATURA_JPG = b"\xff\xd8\xff"
ASSINATURA_PNG = b"\x89PNG\r\n\x1a\n"


def descobrir_formato(conteudo):
    if conteudo.startswith(ASSINATURA_JPG):
        return "jpg"
    if conteudo.startswith(ASSINATURA_PNG):
        return "png"
    return None


# Devolve a mensagem de erro, ou texto vazio se a foto estiver certa
def validar_foto(conteudo):
    if len(conteudo) == 0:
        return "O arquivo da foto está vazio."
    if len(conteudo) > TAMANHO_MAXIMO:
        return "A foto é grande demais. O limite é 5 MB."
    if descobrir_formato(conteudo) is None:
        return "A foto precisa ser JPG ou PNG."
    return ""


# O nome é gerado pelo sistema: o nome original do celular não é usado
def gravar_foto(conteudo):
    nome = uuid.uuid4().hex + "." + descobrir_formato(conteudo)
    pasta = current_app.config["PASTA_UPLOADS"]
    os.makedirs(pasta, exist_ok=True)  # num servidor novo a pasta pode ainda não existir
    caminho = os.path.join(pasta, nome)
    with open(caminho, "wb") as arquivo:
        arquivo.write(conteudo)
    return nome


# Usado quando o atendimento não pôde ser gravado: a foto não pode ficar solta na pasta
def apagar_foto(nome):
    caminho = os.path.join(current_app.config["PASTA_UPLOADS"], nome)
    if os.path.exists(caminho):
        os.remove(caminho)


def enviar_foto(nome):
    # send_from_directory não deixa sair da pasta (bloqueia nomes como ../app.py)
    return send_from_directory(current_app.config["PASTA_UPLOADS"], nome)
