# Descubra BG

Aplicacao Flask para cadastro, consulta e edicao de passeios, prestadores e turistas no Neon.

## Paginas

- `/cadastro` cadastra prestadores, passeios e turistas.
- `/visualizar` lista os tres tipos de registro.
- `/editar/<entidade>/<id>` abre a edicao do registro escolhido.

O sistema usa somente os campos existentes nas tabelas `passeio`, `prestador` e `turista`. Como os IDs inteiros nao possuem valor padrao no banco, o aplicativo gera o proximo ID dentro de uma transacao com bloqueio da tabela.

## Executar localmente

1. Instale Python 3.10 ou superior.
2. Crie e ative um ambiente virtual e instale as dependencias:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Configure a variavel `DATABASE_URL` com a URL PostgreSQL do Neon no PowerShell.
4. Execute `python app.py` e abra `http://127.0.0.1:5000`.

## Render

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Environment variable: `DATABASE_URL` com a URL do Neon

A tabela `turista` recebida nao possui uma coluna que a relacione a um passeio. Por isso, o aplicativo cadastra e edita turistas como registros separados, conforme o esquema atual.
