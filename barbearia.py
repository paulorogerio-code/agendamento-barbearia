#!/usr/bin/env python3
"""Agendamento de barbearia, versão base.

Cliente escolhe serviço, barbeiro e horário livre. Sistema nunca deixa
o mesmo barbeiro com dois clientes ao mesmo tempo, respeita duração do
serviço, almoço e folga, e mostra ao proprietário receita, serviço mais
vendido, horário de pico e faltas.

Uso:
    python3 barbearia.py exemplo
    python3 barbearia.py servicos
    python3 barbearia.py relatorio --senha master123
"""

import argparse
import hashlib
import hmac
import os
import sqlite3
import sys
from datetime import datetime, timedelta

BANCO_PADRAO = "barbearia.db"
SENHA_MASTER_EXEMPLO = "master123"
ABERTURA = 9
FECHAMENTO = 19
ALMOCO_INICIO = 12
ALMOCO_FIM = 13
PASSO_MINUTOS = 10


def conectar(banco=BANCO_PADRAO):
    conn = sqlite3.connect(banco)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS acesso (
            papel TEXT PRIMARY KEY, senha_hash TEXT NOT NULL, sal TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS barbeiro (
            codigo TEXT PRIMARY KEY, nome TEXT NOT NULL, folga_semana INTEGER
        );
        CREATE TABLE IF NOT EXISTS servico (
            codigo TEXT PRIMARY KEY, nome TEXT NOT NULL,
            preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
            duracao_minutos INTEGER NOT NULL CHECK (duracao_minutos > 0)
        );
        CREATE TABLE IF NOT EXISTS agendamento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            barbeiro_codigo TEXT NOT NULL REFERENCES barbeiro(codigo),
            servico_codigo TEXT NOT NULL REFERENCES servico(codigo),
            inicio TEXT NOT NULL, fim TEXT NOT NULL,
            preco_centavos INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'agendado',
            motivo_cancelamento TEXT NOT NULL DEFAULT ''
        );
        """
    )
    return conn


def _hash_senha(senha, sal):
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 100_000).hex()


def definir_senha_master(conn, senha):
    sal = os.urandom(16).hex()
    conn.execute(
        "INSERT OR REPLACE INTO acesso (papel, senha_hash, sal) VALUES ('master', ?, ?)",
        (_hash_senha(senha, sal), sal),
    )
    conn.commit()


def exigir_master(conn, senha):
    linha = conn.execute("SELECT senha_hash, sal FROM acesso WHERE papel = 'master'").fetchone()
    if linha is None or senha is None or not hmac.compare_digest(
        linha["senha_hash"], _hash_senha(senha, linha["sal"])
    ):
        raise PermissionError("relatório exige senha master do proprietário")


def cadastrar_barbeiro(conn, codigo, nome, folga_semana=None):
    conn.execute(
        "INSERT OR REPLACE INTO barbeiro (codigo, nome, folga_semana) VALUES (?, ?, ?)",
        (codigo, nome, folga_semana),
    )
    conn.commit()


def cadastrar_servico(conn, codigo, nome, preco_reais, duracao_minutos):
    conn.execute(
        "INSERT OR REPLACE INTO servico (codigo, nome, preco_centavos, duracao_minutos) VALUES (?, ?, ?, ?)",
        (codigo, nome, round(preco_reais * 100), duracao_minutos),
    )
    conn.commit()


def servicos_publicos(conn):
    return conn.execute(
        "SELECT codigo, nome, preco_centavos, duracao_minutos FROM servico ORDER BY nome"
    ).fetchall()


def _sobrepoe(inicio_a, fim_a, inicio_b, fim_b):
    return inicio_a < fim_b and inicio_b < fim_a


def horario_valido(conn, barbeiro_codigo, inicio, fim):
    barbeiro = conn.execute(
        "SELECT folga_semana FROM barbeiro WHERE codigo = ?", (barbeiro_codigo,)
    ).fetchone()
    if barbeiro is None:
        raise ValueError("barbeiro não encontrado")
    if barbeiro["folga_semana"] is not None and inicio.weekday() == barbeiro["folga_semana"]:
        return False, "barbeiro de folga nesse dia"
    if inicio.hour < ABERTURA or fim > inicio.replace(hour=FECHAMENTO, minute=0):
        return False, "fora do horário de funcionamento"
    almoco_inicio = inicio.replace(hour=ALMOCO_INICIO, minute=0)
    almoco_fim = inicio.replace(hour=ALMOCO_FIM, minute=0)
    if _sobrepoe(inicio, fim, almoco_inicio, almoco_fim):
        return False, "horário de almoço"
    ocupados = conn.execute(
        "SELECT inicio, fim FROM agendamento WHERE barbeiro_codigo = ? AND status IN ('agendado', 'concluido') AND date(inicio) = date(?)",
        (barbeiro_codigo, inicio.isoformat()),
    ).fetchall()
    for ocupado in ocupados:
        if _sobrepoe(
            inicio, fim,
            datetime.fromisoformat(ocupado["inicio"]),
            datetime.fromisoformat(ocupado["fim"]),
        ):
            return False, "barbeiro já tem cliente nesse horário"
    return True, ""


def horarios_livres(conn, barbeiro_codigo, servico_codigo, data):
    servico = conn.execute(
        "SELECT duracao_minutos FROM servico WHERE codigo = ?", (servico_codigo,)
    ).fetchone()
    if servico is None:
        raise ValueError("serviço não encontrado")
    livres = []
    inicio = datetime.fromisoformat(f"{data}T{ABERTURA:02d}:00:00")
    limite = datetime.fromisoformat(f"{data}T{FECHAMENTO:02d}:00:00")
    while inicio + timedelta(minutes=servico["duracao_minutos"]) <= limite:
        fim = inicio + timedelta(minutes=servico["duracao_minutos"])
        valido, _ = horario_valido(conn, barbeiro_codigo, inicio, fim)
        if valido:
            livres.append(inicio.strftime("%H:%M"))
        inicio += timedelta(minutes=PASSO_MINUTOS)
    return livres


def agendar(conn, cliente, barbeiro_codigo, servico_codigo, data, hora):
    servico = conn.execute(
        "SELECT preco_centavos, duracao_minutos FROM servico WHERE codigo = ?", (servico_codigo,)
    ).fetchone()
    if servico is None:
        raise ValueError("serviço não encontrado")
    inicio = datetime.fromisoformat(f"{data}T{hora}:00")
    fim = inicio + timedelta(minutes=servico["duracao_minutos"])
    valido, motivo = horario_valido(conn, barbeiro_codigo, inicio, fim)
    if not valido:
        raise ValueError(motivo)
    cur = conn.execute(
        """
        INSERT INTO agendamento
            (cliente, barbeiro_codigo, servico_codigo, inicio, fim, preco_centavos)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (cliente, barbeiro_codigo, servico_codigo, inicio.isoformat(), fim.isoformat(), servico["preco_centavos"]),
    )
    conn.commit()
    return cur.lastrowid


def cancelar(conn, agendamento_id, motivo):
    if not motivo.strip():
        raise ValueError("cancelamento exige motivo")
    conn.execute(
        "UPDATE agendamento SET status = 'cancelado', motivo_cancelamento = ? WHERE id = ? AND status = 'agendado'",
        (motivo, agendamento_id),
    )
    conn.commit()


def marcar_falta(conn, agendamento_id):
    conn.execute(
        "UPDATE agendamento SET status = 'falta' WHERE id = ? AND status = 'agendado'",
        (agendamento_id,),
    )
    conn.commit()


def concluir(conn, agendamento_id):
    conn.execute(
        "UPDATE agendamento SET status = 'concluido' WHERE id = ? AND status = 'agendado'",
        (agendamento_id,),
    )
    conn.commit()


def agenda_barbeiro(conn, barbeiro_codigo, data):
    return conn.execute(
        """
        SELECT a.id, a.cliente, s.nome AS servico, a.inicio, a.fim, a.status
        FROM agendamento a JOIN servico s ON s.codigo = a.servico_codigo
        WHERE a.barbeiro_codigo = ? AND date(a.inicio) = ? AND a.status != 'cancelado'
        ORDER BY a.inicio
        """,
        (barbeiro_codigo, data),
    ).fetchall()


def relatorio_dia(conn, senha_master, data=None):
    exigir_master(conn, senha_master)
    data = data or datetime.now().date().isoformat()
    concluidos = conn.execute(
        "SELECT COUNT(*) AS qtd, COALESCE(SUM(preco_centavos), 0) AS total FROM agendamento WHERE status = 'concluido' AND date(inicio) = ?",
        (data,),
    ).fetchone()
    previstos = conn.execute(
        "SELECT COALESCE(SUM(preco_centavos), 0) AS total FROM agendamento WHERE status IN ('agendado', 'concluido') AND date(inicio) = ?",
        (data,),
    ).fetchone()
    servicos = conn.execute(
        """
        SELECT s.nome, COUNT(*) AS qtd FROM agendamento a
        JOIN servico s ON s.codigo = a.servico_codigo
        WHERE a.status = 'concluido' AND date(a.inicio) = ?
        GROUP BY s.nome ORDER BY qtd DESC, s.nome
        """,
        (data,),
    ).fetchall()
    faltas = conn.execute(
        "SELECT cliente, COUNT(*) AS qtd FROM agendamento WHERE status = 'falta' GROUP BY cliente ORDER BY qtd DESC"
    ).fetchall()
    pico = conn.execute(
        """
        SELECT strftime('%H', inicio) AS hora, COUNT(*) AS qtd FROM agendamento
        WHERE date(inicio) = ? AND status != 'cancelado'
        GROUP BY hora ORDER BY qtd DESC, hora LIMIT 1
        """,
        (data,),
    ).fetchone()
    return {
        "data": data,
        "atendimentos": concluidos["qtd"],
        "receita_centavos": concluidos["total"],
        "receita_prevista_centavos": previstos["total"],
        "servicos": servicos,
        "faltas": faltas,
        "pico": pico,
    }


def reais(centavos):
    return f"R$ {centavos / 100:.2f}".replace(".", ",")


def montar_exemplo(conn):
    definir_senha_master(conn, SENHA_MASTER_EXEMPLO)
    cadastrar_barbeiro(conn, "rafa", "Rafael", folga_semana=0)
    cadastrar_barbeiro(conn, "leo", "Leonardo", folga_semana=1)
    cadastrar_servico(conn, "corte", "Corte", 40.00, 40)
    cadastrar_servico(conn, "barba", "Barba", 30.00, 30)
    cadastrar_servico(conn, "combo", "Corte e barba", 60.00, 70)
    cadastrar_servico(conn, "sobrancelha", "Sobrancelha", 15.00, 15)
    hoje = datetime.now().date().isoformat()
    a1 = agendar(conn, "Cliente Exemplo A", "rafa", "corte", hoje, "09:00")
    concluir(conn, a1)
    a2 = agendar(conn, "Cliente Exemplo B", "rafa", "combo", hoje, "10:00")
    concluir(conn, a2)
    agendar(conn, "Cliente Exemplo C", "leo", "barba", hoje, "10:00")
    a4 = agendar(conn, "Cliente Exemplo D", "leo", "corte", hoje, "11:00")
    marcar_falta(conn, a4)
    agendar(conn, "Cliente Exemplo E", "rafa", "corte", hoje, "14:00")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Agendamento de barbearia")
    parser.add_argument("--banco", default=BANCO_PADRAO)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("exemplo")
    sub.add_parser("servicos")
    rel = sub.add_parser("relatorio")
    rel.add_argument("--senha", required=True)
    args = parser.parse_args(argv)
    conn = conectar(args.banco)
    try:
        if args.comando == "exemplo":
            montar_exemplo(conn)
            print("Exemplo pronto: senha master de demonstração master123. Troque antes de usar de verdade.")
        elif args.comando == "servicos":
            for s in servicos_publicos(conn):
                print(f"{s['codigo']}  {s['nome']}  {reais(s['preco_centavos'])}  {s['duracao_minutos']} min")
        elif args.comando == "relatorio":
            r = relatorio_dia(conn, args.senha)
            print(
                f"Relatório de {r['data']}: {r['atendimentos']} atendimentos, "
                f"receita {reais(r['receita_centavos'])}, prevista {reais(r['receita_prevista_centavos'])}"
            )
            for linha in r["servicos"]:
                print(f"  {linha['nome']}: {linha['qtd']}")
            if r["pico"]:
                print(f"Horário de pico: {r['pico']['hora']}h")
            for falta in r["faltas"]:
                print(f"Falta registrada: {falta['cliente']} ({falta['qtd']})")
    except (ValueError, PermissionError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
