# Descubra BG - passeios

Aplicacao Flask que administra passeios usando as tabelas e campos ja usados em `app.py`:

- `passeio`: `id_passeio`, `passeio`, `roteiro`, `duracao`, `valor`, `id_prestador`;
- `prestador`: `id_prestador`, `nome`.

A API local disponibiliza `GET /passeios` para consulta JSON. O cadastro, a edicao e a exclusao usam as rotas HTML do Flask (`POST /passeios`, `/passeios/<id>/editar` e `/passeios/<id>/excluir`). Nao ha um servico de API separado entre o site e o banco nos arquivos recebidos.

## Executar no Windows / PowerShell

1. Instale Python 3.10 ou superior.
2. Na pasta do projeto, crie e ative um ambiente virtual:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Configure `DATABASE_URL` no terminal. Nao grave nem compartilhe essa URL:

   ```powershell
   $env:DATABASE_URL = Read-Host "Cole a URL de conexao do Neon"
   ```

4. Inicie o site com `python app.py` e abra `http://127.0.0.1:5000`.

Nao abra `templates/index.html` diretamente como arquivo, pois ele usa Jinja e depende do Flask.

## O que falta para prestadores e turistas

Os arquivos nao documentam uma API externa nem contem rotas CRUD para prestadores ou turistas. So sao conhecidos `id_prestador` e `nome`, usados para listar prestadores no formulario; nao ha campos documentados da tabela de turistas. O projeto nao presume colunas nem grava em endpoints inexistentes.

Para completar esses modulos, sao necessarios os endpoints e metodos HTTP da API (ou seu codigo-fonte), alem dos nomes, tipos e obrigatoriedade das colunas das tabelas `prestador` e `turista`.
