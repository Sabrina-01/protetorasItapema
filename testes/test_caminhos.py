import os
import subprocess
import sys

PASTA_DO_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Programa rodado em outro processo: importa o app como a hospedagem faz e mostra os caminhos
PROGRAMA = """
import sys
sys.path.insert(0, sys.argv[1])
from app import app
from models import db
with app.app_context():
    print(db.engine.url.database)
print(app.config["PASTA_UPLOADS"])
"""


# No PythonAnywhere o site roda a partir de outra pasta. O banco e as fotos têm que
# continuar dentro da pasta do projeto, não na pasta onde o comando foi executado.
def test_caminhos_nao_dependem_da_pasta_de_trabalho(tmp_path):
    ambiente = dict(os.environ)
    ambiente.pop("DATABASE_URL", None)  # sem isso, valeria o banco em memória dos testes
    ambiente["SECRET_KEY"] = "teste"
    resultado = subprocess.run(
        [sys.executable, "-c", PROGRAMA, PASTA_DO_PROJETO],
        cwd=str(tmp_path),
        env=ambiente,
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0, resultado.stderr
    banco, fotos = resultado.stdout.strip().splitlines()

    assert os.path.normcase(banco) == os.path.normcase(os.path.join(PASTA_DO_PROJETO, "instance", "protetoras.db"))
    assert os.path.normcase(fotos) == os.path.normcase(os.path.join(PASTA_DO_PROJETO, "uploads"))
    # Nada foi criado na pasta de onde o comando partiu
    assert os.listdir(str(tmp_path)) == []
