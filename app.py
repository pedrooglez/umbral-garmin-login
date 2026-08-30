#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
UMBRAL · Conexión Garmin provisional.

Flujo:
1. El atleta abre su enlace personal ?a=<uid>
2. Comprobamos que existe y que role='athlete'
3. Si ya tiene token -> mostramos Garmin conectado
4. Si no -> formulario Garmin
5. Hacemos UN login
6. Guardamos únicamente los tokens en Supabase
7. Nunca guardamos la contraseña

Variables de entorno necesarias:
    SUPABASE_URL
    SUPABASE_SERVICE_KEY
"""

import os
import json
import uuid
import html
import urllib.request
import urllib.error
import urllib.parse

from datetime import datetime, timezone
from flask import Flask, request


# ---------------------------------------------------------
# Configuración
# ---------------------------------------------------------

SB_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SB_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

app = Flask(__name__)


# ---------------------------------------------------------
# HTML
# ---------------------------------------------------------

PAGE = """<!doctype html>
<html lang="es">

<head>

<meta charset="utf-8">

<meta
    name="viewport"
    content="width=device-width, initial-scale=1"
>

<title>UMBRAL · Conectar Garmin</title>

<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family:
        -apple-system,
        BlinkMacSystemFont,
        "Segoe UI",
        Roboto,
        sans-serif;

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

    font-size: 22px;

    margin: 0 0 4px;

    color: #4ade80;
}

.sub {

    color: #94a3b8;

    font-size: 14px;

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

    padding: 13px;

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

    padding: 13px;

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

.warn {

    background: #33270d;

    border: 1px solid #854d0e;

    color: #fde68a;
}

.note {

    font-size: 11px;

    color: #64748b;

    margin-top: 16px;

    line-height: 1.6;
}

.status {

    margin-top: 16px;

    font-size: 13px;

    color: #94a3b8;

    line-height: 1.5;
}

</style>

</head>

<body>

<div class="card">

<h1>🌙 Conectar Garmin</h1>

<p class="sub">
UMBRAL · Rendimiento
</p>

__BODY__

</div>

</body>

</html>
"""


FORM = """

<p class="sub">

Hola <b>__NAME__</b>.

Conecta tu cuenta de Garmin para que UMBRAL pueda
sincronizar tus datos de sueño, HRV y recuperación.

</p>

__MSG__

<form method="POST">

<input
    type="hidden"
    name="a"
    value="__AID__"
>

<label>
Email de Garmin Connect
</label>

<input
    type="email"
    name="email"
    required
    autocomplete="username"
>

<label>
Contraseña de Garmin
</label>

<input
    type="password"
    name="pw"
    required
    autocomplete="current-password"
>

<button type="submit">
Conectar Garmin
</button>

</form>

<p class="note">

Tu contraseña se utiliza únicamente para realizar
la conexión inicial con Garmin.

<b>No se guarda en UMBRAL ni en Supabase.</b>

Una vez conectado, guardamos únicamente el permiso
de acceso necesario para sincronizar tus datos.

No vuelvas a pulsar Conectar varias veces si aparece
un error temporal.

</p>

"""


# ---------------------------------------------------------
# Utilidades
# ---------------------------------------------------------

def render(body):

    return PAGE.replace(
        "__BODY__",
        body
    )


def now_iso():

    return datetime.now(
        timezone.utc
    ).isoformat()


def valid_uuid(value):

    try:

        uuid.UUID(value)

        return True

    except Exception:

        return False


# ---------------------------------------------------------
# Supabase
# ---------------------------------------------------------

def supabase_headers():

    return {

        "apikey": SB_KEY,

        "Authorization":
            "Bearer " + SB_KEY,

        "Content-Type":
            "application/json"
    }


def supabase_request(
    path,
    method="GET",
    params=None,
    body=None,
    prefer=None
):

    if not SB_URL:

        raise RuntimeError(
            "SUPABASE_URL no configurada"
        )

    if not SB_KEY:

        raise RuntimeError(
            "SUPABASE_SERVICE_KEY no configurada"
        )

    url = SB_URL + "/rest/v1/" + path

    if params:

        url += "?" + urllib.parse.urlencode(
            params
        )

    headers = supabase_headers()

    if prefer:

        headers["Prefer"] = prefer

    data = None

    if body is not None:

        data = json.dumps(
            body
        ).encode("utf-8")

    req = urllib.request.Request(

        url,

        data=data,

        method=method,

        headers=headers
    )

    try:

        response = urllib.request.urlopen(
            req,
            timeout=20
        )

        raw = response.read()

        if not raw:

            return None

        return json.loads(
            raw.decode("utf-8")
        )

    except urllib.error.HTTPError as e:

        try:

            detail = (
                e.read()
                .decode("utf-8")
            )

        except Exception:

            detail = ""

        print(
            "ERROR SUPABASE:",
            e.code,
            detail,
            flush=True
        )

        raise


def athlete_name(aid):

    if not aid:

        return None

    if not valid_uuid(aid):

        print(
            "UID inválido:",
            aid,
            flush=True
        )

        return None

    try:

        data = supabase_request(

            "profiles",

            params={

                "id":
                    "eq." + aid,

                "role":
                    "eq.athlete",

                "select":
                    "name"
            }
        )

        if not data:

            return None

        return data[0].get(
            "name"
        )

    except Exception as e:

        print(
            "ERROR athlete_name:",
            repr(e),
            flush=True
        )

        return None


def get_garmin_account(aid):

    try:

        data = supabase_request(

            "garmin_accounts",

            params={

                "athlete_id":
                    "eq." + aid,

                "select":
                    "athlete_id,email,token,last_sync,status,last_error,created_at,updated_at"
            }
        )

        if not data:

            return None

        return data[0]

    except Exception as e:

        print(
            "ERROR get_garmin_account:",
            repr(e),
            flush=True
        )

        return None


def save_token(
    aid,
    email,
    token
):

    existing = get_garmin_account(
        aid
    )

    timestamp = now_iso()

    values = {

        "email":
            email,

        "token":
            token,

        "status":
            "connected",

        "last_error":
            None,

        "updated_at":
            timestamp
    }

    if existing:

        supabase_request(

            "garmin_accounts",

            method="PATCH",

            params={

                "athlete_id":
                    "eq." + aid
            },

            body=values,

            prefer="return=minimal"
        )

    else:

        values[
            "athlete_id"
        ] = aid

        values[
            "created_at"
        ] = timestamp

        supabase_request(

            "garmin_accounts",

            method="POST",

            body=values,

            prefer="return=minimal"
        )


# ---------------------------------------------------------
# Vistas auxiliares
# ---------------------------------------------------------

def connection_form(
    aid,
    name,
    message=""
):

    safe_name = html.escape(
        name
    )

    safe_aid = html.escape(
        aid
    )

    return (

        FORM
        .replace(
            "__NAME__",
            safe_name
        )
        .replace(
            "__AID__",
            safe_aid
        )
        .replace(
            "__MSG__",
            message
        )
    )


def connected_page(
    name,
    account
):

    safe_name = html.escape(
        name
    )

    last_sync = (
        account.get("last_sync")
        if account
        else None
    )

    sync_text = ""

    if last_sync:

        sync_text = (
            '<p class="status">'
            'Última sincronización registrada:<br>'
            '<b>'
            + html.escape(str(last_sync))
            + '</b>'
            '</p>'
        )

    return """

<div class="msg ok">

✅ <b>Garmin conectado</b>

<br><br>

Todo listo, __NAME__.

UMBRAL ya tiene permiso para sincronizar
tus datos de Garmin.

</div>

__SYNC__

<p class="note">

No necesitas volver a introducir tu contraseña.

Puedes cerrar esta página.

</p>

""".replace(
        "__NAME__",
        safe_name
    ).replace(
        "__SYNC__",
        sync_text
    )


# ---------------------------------------------------------
# GET
# ---------------------------------------------------------

@app.route(
    "/",
    methods=["GET"]
)
def form():

    aid = (
        request.args.get(
            "a",
            ""
        )
        or ""
    ).strip()

    name = athlete_name(
        aid
    )

    if not name:

        return render(

            '<div class="msg err">'
            'Enlace no válido. '
            'Pide a tu entrenador tu enlace personal.'
            '</div>'
        )

    account = get_garmin_account(
        aid
    )

    # Si ya existe token y no necesita reconexión,
    # NO pedimos otra vez las credenciales.

    if (
        account
        and account.get("token")
        and account.get("status")
        != "reconnect_required"
    ):

        return render(

            connected_page(
                name,
                account
            )
        )

    message = ""

    if (
        account
        and account.get("status")
        == "reconnect_required"
    ):

        message = (

            '<div class="msg warn">'
            'Garmin necesita volver a autorizarse. '
            'Introduce tus datos para reconectar.'
            '</div>'
        )

    return render(

        connection_form(
            aid,
            name,
            message
        )
    )


# ---------------------------------------------------------
# POST
# ---------------------------------------------------------

@app.route(
    "/",
    methods=["POST"]
)
def submit():

    aid = (
        request.form.get(
            "a",
            ""
        )
        or ""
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

    name = athlete_name(
        aid
    )

    if not name:

        return render(

            '<div class="msg err">'
            'Enlace no válido.'
            '</div>'
        )

    # Si ya tenemos un token válido,
    # no hacemos otro login en Garmin.

    existing = get_garmin_account(
        aid
    )

    if (
        existing
        and existing.get("token")
        and existing.get("status")
        != "reconnect_required"
    ):

        return render(

            connected_page(
                name,
                existing
            )
        )

    if not email or not pw:

        return render(

            connection_form(

                aid,

                name,

                '<div class="msg err">'
                'Introduce tu email y contraseña.'
                '</div>'
            )
        )

    try:

        from garminconnect import Garmin

        print(
            "Intentando primer login Garmin:",
            aid,
            flush=True
        )

        garmin = Garmin(
            email,
            pw
        )

        # Evitamos los métodos de login más lentos.
        #
        # En los logs anteriores estos métodos podían
        # superar el timeout de Gunicorn.
        #
        # Nos quedamos con mobile + widget.
        #
        # Cuando Garmin retire el rate limit,
        # mobile debería ser el camino normal.

        try:

            garmin.client.skip_strategies.update({

                "portal+cffi",

                "portal+requests"
            })

        except Exception:

            pass

        garmin.login()

        # Nunca guardamos la contraseña.
        #
        # Guardamos únicamente access token,
        # refresh token y client id serializados.

        token = garmin.client.dumps()

        if not token:

            raise RuntimeError(
                "Garmin no devolvió tokens"
            )

        save_token(
            aid,
            email,
            token
        )

        print(
            "TOKEN GARMIN GUARDADO:",
            aid,
            flush=True
        )

        account = get_garmin_account(
            aid
        )

        return render(

            connected_page(
                name,
                account
            )
        )

    except BaseException as e:

        # No imprimimos email ni contraseña.

        class_name = (
            type(e).__name__
        )

        error_text = str(e)

        print(
            "ERROR GARMIN:",
            class_name,
            error_text[:300],
            flush=True
        )

        combined = (
            class_name
            + " "
            + error_text
        ).lower()

        # ------------------------------
        # 429
        # ------------------------------

        if (
            "toomanyrequests"
            in combined

            or "429"
            in combined

            or "rate limit"
            in combined
        ):

            msg = """

<div class="msg warn">

Garmin ha limitado temporalmente
las nuevas conexiones.

<br><br>

<b>No vuelvas a pulsar Conectar ahora.</b>

Espera unas horas antes de volver
a intentarlo.

</div>

"""

        # ------------------------------
        # MFA / 2FA
        # ------------------------------

        elif (
            "mfa"
            in combined

            or "two-factor"
            in combined

            or "2fa"
            in combined
        ):

            msg = """

<div class="msg warn">

Tu cuenta de Garmin tiene verificación
en dos pasos.

<br><br>

Esta conexión provisional todavía
no admite el código 2FA.

Contacta con tu entrenador para completar
la conexión.

</div>

"""

        # ------------------------------
        # Usuario / contraseña
        # ------------------------------

        elif (
            "invalid username"
            in combined

            or "invalid password"
            in combined

            or "unauthorized"
            in combined

            or "authentication"
            in combined
        ):

            msg = """

<div class="msg err">

Garmin no ha aceptado el email
o la contraseña.

<br><br>

Comprueba que son los mismos datos
que utilizas para entrar en Garmin Connect.

</div>

"""

        # ------------------------------
        # Error genérico
        # ------------------------------

        else:

            msg = """

<div class="msg err">

No se ha podido completar la conexión
con Garmin.

<br><br>

No sigas haciendo intentos consecutivos.

Inténtalo más tarde o contacta
con tu entrenador.

</div>

"""

        return render(

            connection_form(
                aid,
                name,
                msg
            )
        )


# ---------------------------------------------------------
# Inicio local
# ---------------------------------------------------------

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
