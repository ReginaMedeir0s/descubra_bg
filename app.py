import os
from decimal import Decimal, InvalidOperation

import psycopg
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from psycopg.rows import dict_row

app = Flask(__name__)


def conectar():
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    if not database_url.startswith(("postgresql://", "postgres://")):
        raise RuntimeError("DATABASE_URL must be a PostgreSQL connection URL.")
    try:
        return psycopg.connect(database_url, row_factory=dict_row)
    except psycopg.ProgrammingError:
        raise RuntimeError("DATABASE_URL is not a valid PostgreSQL connection URL.") from None


def consultar_passeios(conexao):
    return conexao.execute("""
        SELECT p.id_passeio, p.passeio, p.roteiro, p.duracao, p.valor,
               p.id_prestador, pr.nome AS prestador
        FROM passeio AS p
        JOIN prestador AS pr ON pr.id_prestador = p.id_prestador
        ORDER BY p.id_passeio
    """).fetchall()


def mostrar_pagina(edicao=None, aviso="", status=200):
    with conectar() as conexao:
        passeios = consultar_passeios(conexao)
        prestadores = conexao.execute("""
            SELECT id_prestador, nome
            FROM prestador
            ORDER BY nome, id_prestador
        """).fetchall()

    return render_template(
        "index.html",
        passeios=passeios,
        prestadores=prestadores,
        edicao=edicao,
        aviso=aviso,
    ), status


@app.errorhandler(RuntimeError)
def configuracao_ausente(_erro):
    return render_template(
        "erro.html",
        titulo="Confira a configuração do banco",
        mensagem=(
            "Configure DATABASE_URL com a URL PostgreSQL copiada no painel do Neon. "
            "Ela deve iniciar com postgresql:// ou postgres://. Não use python app.py como valor. "
            "A URL não é exibida por segurança."
        ),
    ), 503


@app.errorhandler(psycopg.OperationalError)
def banco_indisponivel(_erro):
    return render_template(
        "erro.html",
        titulo="Não foi possível conectar ao Neon",
        mensagem=(
            "Confira se DATABASE_URL está configurada corretamente e se o "
            "banco está acessível. A URL de conexão não é exibida por segurança."
        ),
    ), 503


@app.get("/")
def inicio():
    return mostrar_pagina()


@app.get("/passeios")
def listar_passeios():
    with conectar() as conexao:
        return jsonify(consultar_passeios(conexao))


@app.get("/passeios/<int:id_passeio>/editar")
def editar(id_passeio):
    with conectar() as conexao:
        registro = conexao.execute("""
            SELECT id_passeio, passeio, roteiro, duracao, valor, id_prestador
            FROM passeio
            WHERE id_passeio = %s
        """, (id_passeio,)).fetchone()

    if registro is None:
        abort(404)

    return mostrar_pagina(edicao=registro)


@app.post("/passeios")
@app.post("/passeios/<int:id_passeio>/editar")
def salvar(id_passeio=None):
    dados = request.form.to_dict()
    dados["id_passeio"] = id_passeio
    nome = dados.get("passeio", "").strip()
    roteiro = dados.get("roteiro", "").strip()
    duracao = dados.get("duracao", "").strip()

    try:
        valor = Decimal(dados.get("valor", ""))
        prestador = int(dados.get("id_prestador", ""))
        if not valor.is_finite() or not 0 <= valor <= Decimal("99999999.99"):
            raise ValueError
    except (InvalidOperation, ValueError):
        return mostrar_pagina(dados, "Confira o valor e selecione um prestador.", 400)

    if not all((nome, roteiro, duracao)):
        return mostrar_pagina(dados, "Preencha nome, roteiro e duração.", 400)

    campos = (nome, roteiro, duracao, valor, prestador)

    try:
        with conectar() as conexao:
            if id_passeio is None:
                conexao.execute("""
                    INSERT INTO passeio (passeio, roteiro, duracao, valor, id_prestador)
                    VALUES (%s, %s, %s, %s, %s)
                """, campos)
            else:
                resultado = conexao.execute("""
                    UPDATE passeio
                    SET passeio = %s, roteiro = %s, duracao = %s,
                        valor = %s, id_prestador = %s
                    WHERE id_passeio = %s
                """, campos + (id_passeio,))
                if resultado.rowcount == 0:
                    abort(404)
    except psycopg.errors.ForeignKeyViolation:
        return mostrar_pagina(dados, "Selecione um prestador que ainda esteja cadastrado.", 409)

    return redirect(url_for("inicio"))


@app.post("/passeios/<int:id_passeio>/excluir")
def excluir(id_passeio):
    try:
        with conectar() as conexao:
            resultado = conexao.execute(
                "DELETE FROM passeio WHERE id_passeio = %s", (id_passeio,)
            )
            if resultado.rowcount == 0:
                abort(404)
    except psycopg.errors.ForeignKeyViolation:
        return mostrar_pagina(
            aviso="Este passeio tem turistas interessados e não pode ser excluído.",
            status=409,
        )

    return redirect(url_for("inicio"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)


