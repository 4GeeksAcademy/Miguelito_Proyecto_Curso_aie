"""Resend transactional email adapter using environment-provided credentials."""

import json
from html import escape
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlencode

try:  # Package import from repository root.
    from .config import EMAIL_FROM, RESEND_API_KEY, RESET_PASSWORD_URL
except ImportError:  # Direct imports when running from services/api.
    from config import EMAIL_FROM, RESEND_API_KEY, RESET_PASSWORD_URL

RESEND_EMAILS_ENDPOINT = "https://api.resend.com/emails"


def send_password_reset_email(recipient: str, token: str) -> None:
    """Send the reset link through Resend; credentials are never embedded in code."""
    if not RESEND_API_KEY or not EMAIL_FROM:
        raise RuntimeError("RESEND_API_KEY and EMAIL_FROM must be configured")

    separator = "&" if "?" in RESET_PASSWORD_URL else "?"
    reset_url = f"{RESET_PASSWORD_URL}{separator}{urlencode({'token': token})}"
    safe_url = escape(reset_url, quote=True)
    payload = {
        "from": EMAIL_FROM,
        "to": [recipient],
        "subject": "Restablece tu contraseña de HealthCore",
        "text": (
            "Recibimos una solicitud para restablecer tu contraseña. "
            f"Abre este enlace para continuar: {reset_url}\n\n"
            "Si no solicitaste este cambio, puedes ignorar este mensaje."
        ),
        "html": (
            '<!doctype html><html lang="es"><head><meta name="viewport" '
            'content="width=device-width, initial-scale=1.0"></head>'
            '<body style="margin:0;background:#f4f7fb;font-family:Arial,sans-serif;'
            'color:#172033"><main style="max-width:520px;margin:24px auto;padding:24px;'
            'background:#fff;border-radius:12px"><h1 style="font-size:22px">'
            'Restablece tu contraseña</h1><p style="font-size:16px;line-height:1.5">'
            'Recibimos una solicitud para cambiar la contraseña de tu cuenta de HealthCore. '
            'Usa el botón para elegir una nueva contraseña. El enlace caduca pronto y solo '
            'se puede utilizar una vez.</p><p style="margin:28px 0"><a href="'
            f'{safe_url}" style="display:inline-block;padding:14px 20px;background:#1769aa;'
            'color:#fff;text-decoration:none;border-radius:8px;font-weight:bold">'
            'Restablecer contraseña</a></p><p style="font-size:14px;line-height:1.5">'
            'Si no solicitaste este cambio, ignora este correo. Tu contraseña no cambiará.'
            '</p><p style="font-size:12px;color:#5d6878;word-break:break-all">'
            'Si el botón no funciona, copia este enlace en tu navegador:<br>'
            f'<a href="{safe_url}">{safe_url}</a></p></main></body></html>'
        ),
    }
    request = Request(
        RESEND_EMAILS_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "HealthCore-API/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError(f"Resend rejected email with status {response.status}")
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise RuntimeError("Could not deliver password reset email") from error