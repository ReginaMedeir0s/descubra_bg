# Descubra BG

Aplicacao Flask para cadastro, consulta e edicao de passeios, prestadores e turistas no Neon.

## Páginas

- `/` mostra a vitrine pública com passeios futuros ou com horário a combinar. A confirmação de vagas é feita com o prestador.
- `/entrar` abre o login para acessar as três páginas administrativas.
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

### Administração e contatos comerciais

Em **Environment** no Render, mantenha `DATABASE_URL` e adicione:

| Variável | Valor |
| --- | --- |
| `ADMIN_PASSWORD` | Senha longa e exclusiva, com pelo menos 16 caracteres |
| `SESSION_SECRET` | Segredo aleatório com pelo menos 32 caracteres. Gere um com `python -c "import secrets; print(secrets.token_hex(32))"` |
| `PUBLIC_CONTACT_PROVIDER_IDS` | IDs dos prestadores que autorizaram publicar os contatos comerciais, separados por vírgula. Exemplo: `1,3`. Os IDs aparecem na tabela de prestadores da administração. |

Use **Save and deploy** para aplicar os valores. Em execução local, configure essas mesmas variáveis no ambiente do terminal. A administração fica bloqueada até a configuração da senha e do segredo. A vitrine omite os contatos enquanto não houver prestadores autorizados. Confirme que telefone e e-mail cadastrados de cada prestador autorizado são os canais que ele deseja divulgar.

A tabela `turista` recebida nao possui uma coluna que a relacione a um passeio. Por isso, o aplicativo cadastra e edita turistas como registros separados, conforme o esquema atual.
