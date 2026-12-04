import hashlib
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
admin_configurado = len(admin_password) >= 16
session_key = hashlib.sha256(
    f"descubra-bg-session:{session_secret}:{admin_password}".encode()
).hexdigest() if admin_configurado else None
app.config.update(
    SECRET_KEY=session_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get("RENDER") == "true",
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
)
PAGINAS_ADMIN = {
    "cadastro": ("cadastro.html", "Adicionar pacotes e prestadores"),
    "editar": ("editar.html", "Editar ou apagar pacotes"),
}

ENTIDADES = {
    "prestador": {
        "tabela": "prestador",
        "id": "id_prestador",
        "rotulo": "Prestadores",
        "singular": "prestador",
        "campos": [
            {"name": "nome", "label": "Nome", "type": "text", "required": True},
            {"name": "tipo", "label": "Tipo", "type": "select", "options": ["Pessoa Física", "Pessoa Jurídica"], "required": True},
            {"name": "cpf", "label": "CPF", "type": "text"},
            {"name": "cnpj", "label": "CNPJ", "type": "text"},
            {"name": "telefone", "label": "Telefone", "type": "tel", "required": True},
            {"name": "email", "label": "E-mail", "type": "email", "required": True},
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
                numero = Decimal(valor) if valor else None
                if numero is not None and (not numero.is_finite() or numero < 0):
                    raise InvalidOperation
                valores[nome] = numero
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

        if campo.get("required") and valores[nome] is None:
            raise ValueError(f"Preencha o campo {campo['label'].lower()}.")

    if entidade == "prestador":
        tipo = valores["tipo"]
        if tipo not in ("Pessoa Física", "Pessoa Jurídica"):
            raise ValueError("Selecione um tipo de prestador válido.")
        campo, outro = ("cpf", "cnpj") if tipo == "Pessoa Física" else ("cnpj", "cpf")
        if valores[outro]:
            raise ValueError("Informe apenas o documento correspondente ao tipo de pessoa.")
        documento = re.sub(r"[. /-]", "", valores[campo] or "")
        if not documento_valido(documento, campo):
            raise ValueError(f"Informe um {campo.upper()} válido.")
        valores[campo] = documento
        telefone = valores["telefone"]
        if not re.fullmatch(r"\+?[0-9() .-]+", telefone) or not 10 <= len(re.sub(r"[^0-9]", "", telefone)) <= 15:
            raise ValueError("Informe um telefone válido.")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", valores["email"]):
            raise ValueError("Informe um e-mail válido.")
    return valores


def documento_valido(documento, campo):
    tamanho = 11 if campo == "cpf" else 14
    if not re.fullmatch(r"[0-9]{" + str(tamanho) + r"}", documento) or len(set(documento)) == 1:
        return False
    base = [int(d) for d in documento[:-2]]
    pesos = [list(range(10, 1, -1)), list(range(11, 1, -1))] if campo == "cpf" else [
        [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2],
        [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2],
    ]
    for lista in pesos:
        resto = sum(d * p for d, p in zip(base, lista)) % 11
        base.append(0 if resto < 2 else 11 - resto)
    return "".join(map(str, base)) == documento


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
    pagina = PAGINAS_ADMIN.get(request.endpoint)
    if pagina is None:
        return None
    template, titulo = pagina

    if not admin_configurado:
        return render_template(
            template, bloqueado=True, titulo=titulo,
            mensagem="Para liberar esta página, defina ADMIN_PASSWORD no Render.",
        ), 503

    if session.get("admin"):
        if request.method == "POST":
            validar_csrf()
        return None

    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)

    erro = ""
    if request.method == "POST":
        validar_csrf()
        if request.form.get("acao") != "entrar":
            abort(403)
        senha = request.form.get("senha", "")
        if secrets.compare_digest(senha.encode(), admin_password.encode()):
            session.clear()
            session.permanent = True
            session["admin"] = True
            session["csrf"] = secrets.token_urlsafe(32)
            return redirect(url_for(request.endpoint), code=303)
        erro = "Senha incorreta."

    return render_template(
        template, bloqueado=True, titulo=titulo, pode_entrar=True, erro=erro,
    ), 401 if erro else 200


@app.after_request
def evitar_cache_administrativo(resposta):
    if request.endpoint in PAGINAS_ADMIN or request.endpoint == "sair":
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


def validar_csrf():
    esperado = session.get("csrf", "")
    recebido = request.form.get("csrf", "")
    if not esperado or not secrets.compare_digest(esperado.encode(), recebido.encode()):
        abort(400, description="Formulário expirado. Recarregue a página e tente novamente.")


@app.post("/sair")
def sair():
    validar_csrf()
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
                   pr.telefone,
                   CASE WHEN pr.id_prestador = ANY(%s::integer[]) THEN pr.email END AS email
            FROM passeio AS p
            JOIN prestador AS pr ON pr.id_prestador = p.id_prestador
            WHERE p.horario IS NULL OR p.horario >= CURRENT_TIMESTAMP AT TIME ZONE 'America/Sao_Paulo'
            ORDER BY p.horario NULLS LAST, p.id_passeio
        """, (autorizados,)).fetchall()

    for passeio in passeios:
        preparar_contatos(passeio)
    return render_template("catalogo.html", passeios=passeios)


@app.get("/cadastro")
@app.route("/adicionar", methods=["GET", "POST"])
def cadastro():
    erro = ""
    dados = request.form
    entidade = ""

    if request.method == "POST":
        entidade = dados.get("entidade", "")
        if entidade not in ENTIDADES:
            abort(400)
        config = ENTIDADES[entidade]
        try:
            valores = converter_formulario(entidade, dados)
            with conectar() as conexao:
                novo_id = proximo_id(conexao, config["tabela"], config["id"])
                if entidade == "prestador":
                    campo = "cpf" if valores["tipo"] == "Pessoa Física" else "cnpj"
                    duplicado = conexao.execute(
                        f"SELECT 1 FROM prestador WHERE regexp_replace({campo}::text, '[^0-9]', '', 'g') = %s LIMIT 1",
                        (valores[campo],),
                    ).fetchone()
                    if duplicado:
                        raise ValueError(f"Já existe um prestador com este {campo.upper()}.")
                campos = [campo["name"] for campo in config["campos"]]
                colunas_sql = ", ".join([f'"{config["id"]}"'] + [f'"{campo}"' for campo in campos])
                valores_sql = [novo_id] + [valores[campo] for campo in campos]
                marcadores = ", ".join(["%s"] * len(valores_sql))
                conexao.execute(
                    f'INSERT INTO "{config["tabela"]}" ({colunas_sql}) VALUES ({marcadores})',
                    valores_sql,
                )
            return redirect(url_for("cadastro", sucesso=entidade), code=303)
        except ValueError as exc:
            erro = str(exc)
        except psycopg.errors.UniqueViolation:
            erro = "Já existe um cadastro com este documento ou identificador."
        except psycopg.errors.ForeignKeyViolation:
            erro = "O prestador selecionado não está cadastrado."

    with conectar() as conexao:
        prestadores = obter_prestadores(conexao)
    return render_template(
        "cadastro.html",
        entidade=entidade,
        dados=dados,
        sucesso=request.args.get("sucesso"),
        prestadores=prestadores,
        erro=erro,
    ), 400 if erro else 200


@app.get("/visualizar")
@app.get("/entrar")
def administracao_antiga():
    return redirect(url_for("editar"), code=303)


@app.get("/editar/passeio/<int:registro_id>")
def edicao_antiga(registro_id):
    return redirect(url_for("editar", pacote=registro_id), code=303)


@app.route("/pacotes/editar", methods=["GET", "POST"])
def editar():
    registro_id = request.args.get("pacote", type=int)
    if "pacote" in request.args and registro_id is None:
        abort(404)

    config = ENTIDADES["passeio"]
    erro = ""
    status = 200
    if request.method == "POST":
        if registro_id is None:
            abort(400)
        acao = request.form.get("acao")
        try:
            with conectar() as conexao:
                if acao == "apagar":
                    resultado = conexao.execute(
                        "DELETE FROM passeio WHERE id_passeio = %s", (registro_id,)
                    )
                elif acao == "salvar":
                    valores = converter_formulario("passeio", request.form)
                    resultado = conexao.execute("""
                        UPDATE passeio
                        SET passeio = %(passeio)s, roteiro = %(roteiro)s, horario = %(horario)s,
                            valor = %(valor)s, duracao = %(duracao)s, id_prestador = %(id_prestador)s
                        WHERE id_passeio = %(registro_id)s
                    """, {**valores, "registro_id": registro_id})
                else:
                    abort(400)
                if resultado.rowcount == 0:
                    abort(404)
            return redirect(url_for("editar", sucesso=acao), code=303)
        except ValueError as exc:
            erro, status = str(exc), 400
        except psycopg.errors.ForeignKeyViolation:
            if acao == "apagar":
                erro = "Este pacote está vinculado a outro registro e não pode ser apagado."
            else:
                erro = "O prestador selecionado não está cadastrado."
            status = 409

    with conectar() as conexao:
        pacotes = conexao.execute("""
            SELECT p.id_passeio, p.passeio, p.horario, pr.nome AS prestador
            FROM passeio AS p
            LEFT JOIN prestador AS pr ON pr.id_prestador = p.id_prestador
            ORDER BY p.id_passeio
        """).fetchall()
        valores, prestadores = None, []
        if registro_id is not None:
            registro = conexao.execute("""
                SELECT passeio, roteiro, horario, valor, duracao, id_prestador
                FROM passeio WHERE id_passeio = %s
            """, (registro_id,)).fetchone()
            if registro is None:
                abort(404)
            valores = valores_para_formulario("passeio", registro)
            prestadores = obter_prestadores(conexao)
            if erro and request.form.get("acao") == "salvar":
                valores.update(request.form)

    return render_template(
        "editar.html", pacotes=pacotes, valores=valores, prestadores=prestadores,
        campos=config["campos"], registro_id=registro_id, erro=erro,
        sucesso=request.args.get("sucesso"),
    ), status


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
