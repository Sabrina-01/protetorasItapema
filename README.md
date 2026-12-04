# Protetoras em Ação — Registro de Atendimentos

Sistema web desenvolvido para apoiar o registro, a consulta e a emissão de relatórios dos atendimentos realizados pela associação Protetoras em Ação, em Itapema (SC).

**Projeto:** Engenharia de Software I — 2026  
**Equipe:** Dhavi Grandó, Henrique De Souza e Sabrina Medeiros  
**Aplicação publicada:** https://protetorasitapema.pythonanywhere.com/

> Este repositório contém o código-fonte da aplicação. Não contém o banco de dados de produção, fotografias, backups nem credenciais da associação.

## Funcionalidades

- Autenticação de usuários com perfis de voluntário e coordenação.
- Cadastro de atendimentos com data, tipo de ação, local, descrição e fotografias.
- Consulta do histórico com filtros.
- Visualização dos detalhes de cada atendimento.
- Edição de atendimentos pela coordenação, incluindo remoção e substituição de fotografias.
- Cadastro e gerenciamento de voluntários pela coordenação.
- Geração de relatórios por período e exportação em PDF.
- Consulta pública de relatórios liberados pela coordenação, quando habilitada na configuração.
- Proteção dos formulários contra CSRF, validação de dados e controle de tentativas de login.
- Rotina de backup do banco SQLite e dos arquivos enviados.

## Tecnologias

- Python 3.13
- Flask
- Flask-Login
- Flask-SQLAlchemy / SQLAlchemy
- SQLite
- HTML e CSS
- ReportLab (geração de PDF)
- pytest e pypdf (testes)

## Estrutura do projeto

```text
.
├── app.py
├── models.py
├── arquivos.py
├── backup.py
├── pdf.py
├── carregar_exemplos.py
├── requirements.txt
├── requirements-teste.txt
├── rotas/
├── templates/
├── static/
├── testes/
└── uploads/
```

## Requisitos

- Python 3.13 (ou versão compatível com as dependências listadas).
- pip.

## Instalação e execução local

1. Clone o repositório e entre na pasta do projeto:

   ```bash
   git clone URL_DO_REPOSITORIO
   cd protetoras-registro-atendimentos
   ```

2. Crie e ative um ambiente virtual:

   **Windows (PowerShell):**

   ```powershell
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   **Linux/macOS:**

   ```bash
   python3.13 -m venv .venv
   source .venv/bin/activate
   ```

3. Instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure uma chave de sessão aleatória. Ela deve ser mantida em segredo e não deve ser commitada:

   **Windows (PowerShell):**

   ```powershell
   $env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
   ```

   **Linux/macOS:**

   ```bash
   export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
   ```

5. Crie o banco e a primeira conta de coordenação:

   ```bash
   flask --app app criar-banco
   flask --app app criar-coordenacao
   ```

   O comando solicita nome, e-mail e senha. Use uma senha forte. Não utilize credenciais reais da associação em demonstrações públicas.

6. Inicie o servidor local:

   ```bash
   flask --app app run
   ```

7. Acesse http://127.0.0.1:5000 e entre com a conta de coordenação criada no passo 5.

### Configurações opcionais

| Variável | Finalidade | Padrão |
|---|---|---|
| `SECRET_KEY` | Protege as sessões de login. Defina uma chave aleatória longa. | Uma chave temporária é gerada; sessões são invalidadas ao reiniciar. |
| `DATABASE_URL` | Define o endereço do banco de dados. | SQLite em `instance/protetoras.db`. |
| `CONSULTA_PUBLICA` | Use `1` para habilitar a página pública de relatórios liberados pela coordenação. | Desabilitada. |

A consulta pública só deve ser habilitada se a associação decidir utilizar esse recurso e estiver ciente das informações exibidas.

## Testes automatizados

Instale as dependências de teste:

```bash
pip install -r requirements-teste.txt
```

Execute a suíte:

```bash
pytest -q
```

Os testes utilizam um banco SQLite separado em memória por padrão. **Não configure `BANCO_DE_TESTE` para apontar para o banco de produção.**

Na validação realizada no ambiente PythonAnywhere, a suíte apresentou **59 testes aprovados**. O ambiente também exibiu avisos de depreciação de bibliotecas; eles não impediram a aprovação dos testes.

## Dados de demonstração

O script `carregar_exemplos.py` permite criar registros fictícios para demonstração e testes de volume. Leia o próprio script antes de utilizá-lo. **Não execute esse script no ambiente de produção da associação.** Os dados gerados são exclusivamente demonstrativos e devem ser mantidos separados dos dados reais.

## Backup

Para gerar uma cópia de segurança local:

```bash
python backup.py
```

O backup inclui o banco SQLite e os arquivos enviados. Mantenha cópias em local seguro e restrinja o acesso, pois podem conter informações operacionais e fotografias. Não publique backups no GitHub.

## Publicação

A aplicação está hospedada no PythonAnywhere:

https://protetorasitapema.pythonanywhere.com/

A configuração de produção utiliza variáveis de ambiente e diretórios de dados fora do controle de versão. Para uma nova implantação, configure o ambiente virtual, instale `requirements.txt`, configure `SECRET_KEY` e `DATABASE_URL` conforme o ambiente, crie o banco e a conta inicial de coordenação e configure o WSGI e o mapeamento de arquivos estáticos no provedor.

**Não copie para o repositório público** o arquivo WSGI de produção, a chave secreta, o banco, as fotos, os backups ou credenciais de usuários.

## Privacidade e segurança

- Não são versionados banco de dados, fotos, backups, chaves ou arquivos `.env`.
- Utilize somente dados fictícios em ambientes de demonstração.
- Não inclua informações pessoais de voluntários, atendidos ou membros da comunidade em issues, commits, capturas públicas ou documentação aberta.
- O acesso à aplicação publicada é controlado por contas cadastradas pela coordenação.

## Equipe

- Dhavi Grandó — desenvolvimento e contato com a associação.
- Henrique De Souza — testes e documentação.
- Sabrina Medeiros — documentação final, desenvolvimento e implantação.
