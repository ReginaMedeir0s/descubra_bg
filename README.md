# Descubra BG

Catálogo de pacotes em Barra Grande. O aplicativo usa Flask e o banco PostgreSQL do Neon.

- `/` mostra os pacotes oferecidos e os telefones cadastrados para a demonstração.
- `/adicionar` cadastra prestadores e pacotes na mesma página.
- `/pacotes/editar` permite editar ou apagar pacotes. A exclusão exige confirmação.

As páginas de gerenciamento pedem a senha de acesso no próprio formulário quando necessário. Depois de entrar, a sessão permite usar as duas páginas. O site não cadastra turistas nem altera a tabela de turistas existente.

## Render

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- `DATABASE_URL`: URL de conexão do Neon.
- `ADMIN_PASSWORD`: senha longa e exclusiva, com pelo menos 16 caracteres. Para gerar uma senha, execute `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
- `PUBLIC_CONTACT_PROVIDER_IDS`: Configuração opcional para exibir e-mails. Informe os IDs dos prestadores separados por vírgula. Os telefones cadastrados aparecem sem essa configuração.

Defina as variáveis em **Environment** e use **Save and deploy**. Para consultar os IDs dos prestadores no Neon, execute `SELECT id_prestador, nome FROM prestador ORDER BY id_prestador;`.

## Execução local

Instale as dependências com `pip install -r requirements.txt`, configure as variáveis no terminal, execute `python app.py` e abra `http://127.0.0.1:5000`.
