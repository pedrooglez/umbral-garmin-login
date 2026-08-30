#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
UMBRAL · Página web de alta de Garmin para atletas.

El atleta abre su enlace personal:
?a=<su_uid>

Introduce su email y contraseña de Garmin.
La contraseña NO se guarda.
Solo se guarda el token de acceso en Supabase.

Variables de entorno necesarias:
    SUPABASE_URL
    SUPABASE_SERVICE_KEY
"""

import os
import json
import urllib.request
import urllib.error

from flask import Flask, request


SB_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SB_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

app = Flask(__name__)


PAGE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">

<title>UMBRAL · Conectar Garmin</title>

<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0a0e14;
    color: #e2e8f0;
    display: flex;
    min-height: 100vh;
    align-items: center;
    justify-content: center;
    padding: 20px;
}

.card {
    background: #0d1117;
    border: 1px solid #1e2535;
    border-radius: 16px;
    padding: 28px 22px;
    max-width: 400px;
    width: 100%;
}

h1 {
    font-size: 20px;
    margin: 0 0 4px;
    color: #4ade80;
}

.sub {
    color: #94a3b8;
    font-size: 13px;
    margin: 0 0 20px;
}

label {
    display: block;
    font-size: 12px;
    color: #94a3b8;
    margin: 14px 0 5px;
    text-transform: uppercase;
    letter-spacing: 1px;
}

input {
    width: 100%;
    padding: 12px;
    background: #0a0e14;
    border: 1px solid #1e2535;
    border-radius: 10px;
    color: #e2e8f0;
    font-size: 16px;
}

button {
    width: 100%;
    margin-top: 20px;
    padding: 14px;
    background: #22c55e;
    color: #052e16;
    border: 0;
    border-radius: 10px;
    font-size: 16px;
    font-weight: 700;
    cursor: pointer;
}

.msg {
    padding: 12px;
    border-radius: 10px;
    margin-bottom: 16px;
    font-size: 14px;
    line-height: 1.5;
}

.err {
    background: #3f1d1d;
    border: 1px solid #7f1d1d;
    color: #fca5a5;
}

.ok {
    background: #14311d;
    border: 1px solid #166534;
    color: #86efac;
}

.note {
    font-size: 11px;
    color: #475569;
    margin-top: 16px;
    line-height: 1.6;
}

</style>
</head>

<body>

<div class="card">

<h1>🌙 Conectar Garmin</h1>

<p class="sub">UMBRAL · Rendimiento</p>

__BODY__

</div>

</body>
</html>
"""


FORM = """
<p class="sub">
Hola <b>__NAME__</b>. Conecta tu Garmin para que tu entrenador pueda sincronizar
tus datos de sueño, HRV y recuperación.
</p>

__MSG__

<form method="POST">

<input type="hidden" name="a" value="__AID__">

<label>Email de Garmin Connect</label>

<input
    type="email"
    name="email"
    required
    autocomplete="username"
>

<label>Contraseña de Garmin</label>

<input
    type="password"
    name="pw"
    required
    autocomplete="current-password"
>

<button type="submit">
Conectar
</button>

</form>

<p class="note">
Tu contraseña solo se utiliza durante el proceso de conexión y
<b>no se guarda</b> en ningún sitio.

Solo se guarda un permiso de acceso (token) para poder sincronizar tus datos.

Tu entrenador nunca puede ver tu contraseña.

Si tienes verificación en dos pasos (2FA) activada en Garmin, esta versión puede
no completar correctamente la conexión.
</p>
"""


def _h():
    return {
        "apikey": SB_KEY,
        "Authorization": "Bearer " + SB_KEY,
        "Content-Type": "application/json",
    }


def athlete_name(aid):

    if not aid:
        print("ERROR: no se recibió UID del atleta", flush=True)
        return None

    if not SB_URL:
        print("ERROR: SUPABASE_URL no está configurada", flush=True)
        return None

    if not SB_KEY:
        print("ERROR: SUPABASE_SERVICE_KEY no está configurada", flush=True)
        return None

    try:

        url = (
            SB_URL
            + "/rest/v1/profiles"
            + "?id=eq."
            + aid
            + "&role=eq.athlete"
            + "&select=name"
        )

        print("Consultando Supabase:", url, flush=True)

        req = urllib.request.Request(
            url,
            headers=_h()
        )

        response = urllib.request.urlopen(
            req,
            timeout=20
        )

        data = json.load(response)

        print("Respuesta Supabase:", data, flush=True)

        if not data:
            print(
                "No existe atleta con UID:",
                aid,
                flush=True
            )
            return None

        return data[0]["name"]

    except urllib.error.HTTPError as e:

        try:
            error_body = e.read().decode("utf-8")
        except Exception:
            error_body = ""

        print(
            "ERROR HTTP SUPABASE:",
            e.code,
            e.reason,
            error_body,
            flush=True
        )

        return None

    except Exception as e:

        print(
            "ERROR SUPABASE:",
            repr(e),
            flush=True
        )

        return None


def save_token(aid, email, token):

    body = json.dumps({
        "athlete_id": aid,
        "email": email,
        "token": token
    }).encode()

    headers = _h()

    headers["Prefer"] = (
        "resolution=merge-duplicates,"
        "return=minimal"
    )

    req = urllib.request.Request(
        SB_URL + "/rest/v1/garmin_accounts",
        data=body,
        method="POST",
        headers=headers
    )

    urllib.request.urlopen(
        req,
        timeout=30
    )


def render(body):

    return PAGE.replace(
        "__BODY__",
        body
    )


@app.route("/", methods=["GET"])
def form():

    aid = request.args.get(
        "a",
        ""
    ).strip()

    name = athlete_name(aid)

    if not name:

        return render(
            '<div class="msg err">'
            'Enlace no válido. '
            'Pide a tu entrenador tu enlace personal.'
            '</div>'
        )

    body = (
        FORM
        .replace("__NAME__", name)
        .replace("__AID__", aid)
        .replace("__MSG__", "")
    )

    return render(body)


@app.route("/", methods=["POST"])
def submit():

    aid = request.form.get(
        "a",
        ""
    ).strip()

    email = (
        request.form.get(
            "email",
            ""
        )
        or ""
    ).strip()

    pw = (
        request.form.get(
            "pw",
            ""
        )
        or ""
    )

    name = athlete_name(aid)

    if not name:

        return render(
            '<div class="msg err">'
            'Enlace no válido.'
            '</div>'
        )

    try:

        from garminconnect import Garmin

        print(
            "Intentando conexión Garmin para:",
            aid,
            flush=True
        )

        garmin = Garmin(
            email,
            pw
        )

        garmin.login()

        token = garmin.client.dumps()

        save_token(
            aid,
            email,
            token
        )

        print(
            "Garmin conectado correctamente:",
            aid,
            flush=True
        )

        body = (
            '<div class="msg ok">'
            '✅ ¡Listo, '
            + name
            + '! Tu Garmin ya está conectado. '
            'Tus datos aparecerán en UMBRAL '
            'en las próximas horas. '
            'Puedes cerrar esta página.'
            '</div>'
        )

        return render(body)

    except Exception as e:

        print(
            "ERROR GARMIN:",
            repr(e),
            flush=True
        )

        msg = str(e)[:160]

        body = (
            FORM
            .replace("__NAME__", name)
            .replace("__AID__", aid)
            .replace(
                "__MSG__",
                '<div class="msg err">'
                'No se pudo conectar: '
                + msg
                + '</div>'
            )
        )

        return render(body)


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(
            os.environ.get(
                "PORT",
                "8080"
            )
        )
    )
