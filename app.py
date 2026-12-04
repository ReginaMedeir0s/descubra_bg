import os
import re
import secrets
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

import psycopg
from flask import Flask, abort, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row

app = Flask(__name__)
admin_password = os.environ.get("ADMIN_PASSWORD", "")
session_secret = os.environ.get("SESSION_SECRET", "")
admin_configurado = len(admin_password) >= 16 and len(session_secret) >= 32
app.config.update(
    SECRET_KEY=session_secret if admin_configurado else None,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get("RENDER") == "true",
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
)
ROTAS_PRIVADAS = {"cadastro", "visualizar", "editar", "sair"}

ENTIDADES = {
    "prestador": {
        "tabela": "prestador",
        "id": "id_prestador",
        "rotulo": "Prestadores",
        "singular": "prestador",
        "campos": [
            {"name": "nome", "label": "Nome", "type": "text", "required": True},
            {"name": "tipo", "label": "Tipo", "type": "select", "options": ["Pessoa Física", "Pessoa Jurídica"]},
            {"name": "cpf", "label": "CPF", "type": "text"},
            {"name": "cnpj", "label": "CNPJ", "type": "text"},
            {"name": "telefone", "label": "Telefone", "type": "tel"},
            {"name": "email", "label": "E-mail", "type": "email"},
        ],
    },
    "passeio": {
        "tabela": "passeio",
        "id": "id_passeio",
        "rotulo": "Passeios",
        "singular": "passeio",
        "campos": [
            {"name": "passeio", "label": "Nome do passeio", "type": "text", "required": True},
            {"name": "roteiro", "label": "Roteiro", "type": "textarea"},
            {"name": "horario", "label": "Data e horário", "type": "datetime-local"},
            {"name": "valor", "label": "Valor (R$)", "type": "number"},
            {"name": "duracao", "label": "Duração", "type": "text"},
            {"name": "id_prestador", "label": "Prestador", "type": "select-prestador", "required": True},
        ],
    },
    "turista": {
        "tabela": "turista",
        "id": "id_turista",
        "rotulo": "Turistas",
        "singular": "turista",
        "campos": [
            {"name": "nome", "label": "Nome", "type": "text", "required": True},
            {"name": "telefone", "label": "Telefone", "type": "tel"},
            {"name": "email", "label": "E-mail", "type": "email"},
        ],
    },
}


def conectar():
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url.startswith(("postgresql://", "postgres://")):
        raise RuntimeError("DATABASE_URL precisa conter a URL PostgreSQL do Neon.")
    try:
        return psycopg.connect(database_url, row_factory=dict_row)
    except psycopg.ProgrammingError:
        raise RuntimeError("DATABASE_URL não tem um formato PostgreSQL válido.") from None


def obter_prestadores(conexao):
    return conexao.execute(
        "SELECT id_prestador, nome FROM prestador ORDER BY nome, id_prestador"
    ).fetchall()


def proximo_id(conexao, tabela, coluna_id):
    # Os IDs existentes são inteiros sem valor padrão no banco.
    # O bloqueio serializa novos cadastros para evitar IDs repetidos.
    conexao.execute(f'LOCK TABLE "{tabela}" IN EXCLUSIVE MODE')
    resultado = conexao.execute(
        f'SELECT COALESCE(MAX("{coluna_id}"), 0) + 1 AS proximo FROM "{tabela}"'
    ).fetchone()
    return resultado["proximo"]


def converter_formulario(entidade, formulario):
    config = ENTIDADES[entidade]
    valores = {}
    for campo in config["campos"]:
        nome = campo["name"]
        valor = formulario.get(nome, "").strip()
        if campo["type"] == "number":
            try:
                valores[nome] = Decimal(valor) if valor else None
            except InvalidOperation:
                raise ValueError("Informe um valor numérico válido.")
        elif campo["type"] == "datetime-local":
            try:
                valores[nome] = datetime.fromisoformat(valor) if valor else None
            except ValueError:
                raise ValueError("Confira a data e o horário.")
        elif nome == "id_prestador":
            try:
                valores[nome] = int(valor)
            except ValueError:
                raise ValueError("Selecione um prestador.")
        else:
            valores[nome] = valor or None

        if campo.get("required") and not valores[nome]:
            raise ValueError(f"Preencha o campo {campo['label'].lower()}.")

    return valores


def valores_para_formulario(entidade, registro):
    valores = dict(registro)
    if entidade == "passeio" and valores.get("horario"):
        valores["horario"] = valores["horario"].strftime("%Y-%m-%dT%H:%M")
    return valores


@app.errorhandler(RuntimeError)
def configuracao_invalida(_erro):
    return render_template(
        "erro.html",
        titulo="Confira a configuração do banco",
        mensagem=(
            "Configure DATABASE_URL com a URL PostgreSQL do Neon no Render. "
            "O valor não é exibido por segurança."
        ),
    ), 503


@app.errorhandler(psycopg.OperationalError)
def banco_indisponivel(_erro):
    return render_template(
        "erro.html",
        titulo="Não foi possível conectar ao Neon",
        mensagem="Confira a DATABASE_URL nas variáveis de ambiente do Render.",
    ), 503


@app.before_request
def proteger_administracao():
    if request.endpoint not in ROTAS_PRIVADAS:
        return None
    if not admin_configurado or not session.get("admin"):
        return redirect(url_for("entrar"), code=303)
    if request.method == "POST":
        validar_csrf()
    return None


@app.after_request
def evitar_cache_administrativo(resposta):
    if request.endpoint in ROTAS_PRIVADAS or request.endpoint == "entrar":
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


def validar_csrf():
    esperado = session.get("csrf", "")
    recebido = request.form.get("csrf", "")
    if not esperado or not secrets.compare_digest(esperado.encode(), recebido.encode()):
        abort(400, description="Formulário expirado. Recarregue a página e tente novamente.")


@app.route("/entrar", methods=["GET", "POST"])
def entrar():
    if not admin_configurado:
        return render_template(
            "erro.html",
            titulo="Área administrativa indisponível",
            mensagem=(
                "Para habilitar cadastro e edição, abra Environment no painel do Render. "
                "Defina ADMIN_PASSWORD com pelo menos 16 caracteres e SESSION_SECRET "
                "com uma chave aleatória de pelo menos 32 caracteres. Depois salve e publique."
            ),
        ), 503

    if session.get("admin"):
        return redirect(url_for("visualizar"), code=303)
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    if request.method == "POST":
        validar_csrf()
        senha = request.form.get("senha", "")
        if secrets.compare_digest(senha.encode(), admin_password.encode()):
            session.clear()
            session.permanent = True
            session["admin"] = True
            session["csrf"] = secrets.token_urlsafe(32)
            return redirect(url_for("visualizar"), code=303)
        return render_template("entrar.html", erro="Senha incorreta."), 401
    return render_template("entrar.html")


@app.post("/sair")
def sair():
    session.clear()
    return redirect(url_for("inicio"), code=303)


def prestadores_com_contato_publico():
    ids = os.environ.get("PUBLIC_CONTACT_PROVIDER_IDS", "").split(",")
    autorizados = []
    for item in ids:
        valor = item.strip()
        if re.fullmatch(r"[1-9][0-9]{0,9}", valor) and int(valor) <= 2147483647:
            autorizados.append(int(valor))
    return autorizados


def preparar_contatos(passeio):
    telefone = (passeio.pop("telefone", None) or "").strip()
    email = (passeio.pop("email", None) or "").strip()
    if re.fullmatch(r"\+?[0-9() .-]+", telefone):
        digitos = re.sub(r"[^0-9]", "", telefone)
        if 10 <= len(digitos) <= 15:
            passeio["telefone"] = telefone
            passeio["telefone_link"] = ("+" if telefone.startswith("+") else "") + digitos
    if re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email):
        passeio["email"] = email


@app.get("/")
def inicio():
    autorizados = prestadores_com_contato_publico()
    with conectar() as conexao:
        passeios = conexao.execute("""
            SELECT p.passeio, p.roteiro, p.horario, p.valor, p.duracao,
                   pr.nome AS prestador,
                   CASE WHEN pr.id_prestador = ANY(%s::integer[]) THEN pr.telefone END AS telefone,
                   CASE WHEN pr.id_prestador = ANY(%s::integer[]) THEN pr.email END AS email
            FROM passeio AS p
            JOIN prestador AS pr ON pr.id_prestador = p.id_prestador
            WHERE p.horario IS NULL OR p.horario >= CURRENT_TIMESTAMP AT TIME ZONE 'America/Sao_Paulo'
            ORDER BY p.horario NULLS LAST, p.id_passeio
        """, (autorizados, autorizados)).fetchall()

    for passeio in passeios:
        preparar_contatos(passeio)
    return render_template("catalogo.html", passeios=passeios)


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    erro = ""
    dados = request.form
    entidade = request.args.get("tipo", "prestador")
    if entidade not in ENTIDADES:
        entidade = "prestador"

    if request.method == "POST":
        entidade = dados.get("entidade", "")
        if entidade not in ENTIDADES:
            abort(400)
        config = ENTIDADES[entidade]
        try:
            valores = converter_formulario(entidade, dados)
            with conectar() as conexao:
                novo_id = proximo_id(conexao, config["tabela"], config["id"])
                campos = [campo["name"] for campo in config["campos"]]
                colunas_sql = ", ".join([f'"{config["id"]}"'] + [f'"{campo}"' for campo in campos])
                valores_sql = [novo_id] + [valores[campo] for campo in campos]
                marcadores = ", ".join(["%s"] * len(valores_sql))
                conexao.execute(
                    f'INSERT INTO "{config["tabela"]}" ({colunas_sql}) VALUES ({marcadores})',
                    valores_sql,
                )
            return redirect(url_for("visualizar", sucesso=f'{config["singular"]}_cadastrado'))
        except ValueError as exc:
            erro = str(exc)
        except psycopg.errors.ForeignKeyViolation:
            erro = "O prestador selecionado não está cadastrado."

    with conectar() as conexao:
        prestadores = obter_prestadores(conexao)
    return render_template(
        "cadastro.html",
        entidade=entidade,
        dados=dados,
        prestadores=prestadores,
        erro=erro,
    ), 400 if erro else 200


@app.get("/visualizar")
def visualizar():
    with conectar() as conexao:
        passeios = conexao.execute("""
            SELECT p.id_passeio, p.passeio, p.roteiro, p.horario, p.valor,
                   p.duracao, p.id_prestador, pr.nome AS prestador
            FROM passeio AS p
            LEFT JOIN prestador AS pr ON pr.id_prestador = p.id_prestador
            ORDER BY p.id_passeio
        """).fetchall()
        prestadores = conexao.execute("""
            SELECT id_prestador, nome, tipo, cpf, cnpj, telefone, email
            FROM prestador ORDER BY id_prestador
        """).fetchall()
        turistas = conexao.execute("""
            SELECT id_turista, nome, telefone, email
            FROM turista ORDER BY id_turista
        """).fetchall()

    mensagens = {
        "prestador_cadastrado": "Prestador cadastrado.",
        "passeio_cadastrado": "Passeio cadastrado.",
        "turista_cadastrado": "Turista cadastrado.",
        "prestador_atualizado": "Prestador atualizado.",
        "passeio_atualizado": "Passeio atualizado.",
        "turista_atualizado": "Turista atualizado.",
    }
    aviso = mensagens.get(request.args.get("sucesso"), "")
    return render_template(
        "visualizar.html",
        passeios=passeios,
        prestadores=prestadores,
        turistas=turistas,
        aviso=aviso,
    )


@app.route("/editar/<entidade>/<int:registro_id>", methods=["GET", "POST"])
def editar(entidade, registro_id):
    if entidade not in ENTIDADES:
        abort(404)
    config = ENTIDADES[entidade]
    erro = ""

    if request.method == "POST":
        try:
            valores = converter_formulario(entidade, request.form)
            campos = [campo["name"] for campo in config["campos"]]
            atribuicoes = ", ".join(f'"{campo}" = %s' for campo in campos)
            parametros = [valores[campo] for campo in campos] + [registro_id]
            with conectar() as conexao:
                resultado = conexao.execute(
                    f'UPDATE "{config["tabela"]}" SET {atribuicoes} WHERE "{config["id"]}" = %s',
                    parametros,
                )
                if resultado.rowcount == 0:
                    abort(404)
            return redirect(url_for("visualizar", sucesso=f'{config["singular"]}_atualizado'))
        except ValueError as exc:
            erro = str(exc)
        except psycopg.errors.ForeignKeyViolation:
            erro = "O prestador selecionado não está cadastrado."

    with conectar() as conexao:
        registro = conexao.execute(
            f'SELECT * FROM "{config["tabela"]}" WHERE "{config["id"]}" = %s',
            (registro_id,),
        ).fetchone()
        prestadores = obter_prestadores(conexao) if entidade == "passeio" else []

    if registro is None:
        abort(404)

    return render_template(
        "editar.html",
        entidade=entidade,
        rotulo=config["rotulo"],
        rotulo_singular=config["singular"],
        campos=config["campos"],
        valores=valores_para_formulario(entidade, registro),
        prestadores=prestadores,
        registro_id=registro_id,
        erro=erro,
    ), 400 if erro else 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
