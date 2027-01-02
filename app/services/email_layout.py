"""Mise en page commune à tous les emails : ceux du back et ceux de Supabase.

Tableaux et styles en ligne : c'est ce que lisent Gmail, Outlook et Apple Mail.
Les textes reçus ici sont du HTML : échapper avant tout ce qu'un utilisateur a saisi.
"""

# Couleurs de la marque Motango SV, les mêmes que dans src/index.css du front.
BRAND = "Motango SV"
FLEUVE, LATERITE, INK, MUTED, LINE, PAGE = "#0e3f46", "#c2460a", "#10201f", "#4a5d5c", "#d5dedc", "#f1f5f3"
FONT = "font-family:Inter,'Segoe UI',Helvetica,Arial,sans-serif;"
WIDTH = 560


def _button(label: str, url: str) -> str:
    return f"""
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:28px 0;">
            <tr><td align="center" bgcolor="{LATERITE}" style="border-radius:999px;">
              <a href="{url}" style="display:inline-block;padding:15px 32px;{FONT}font-size:16px;line-height:20px;font-weight:600;color:#ffffff;text-decoration:none;border-radius:999px;">{label}</a>
            </td></tr>
          </table>"""


def _details(rows: list[tuple[str, str]]) -> str:
    cells = "".join(
        f"""
            <tr>
              <td valign="top" style="padding:12px 0 12px 18px;{FONT}font-size:14px;line-height:20px;color:{MUTED};width:34%;">{label}</td>
              <td valign="top" style="padding:12px 18px;{FONT}font-size:14px;line-height:20px;color:{INK};font-weight:600;word-break:break-word;">{value}</td>
            </tr>"""
        for label, value in rows
    )
    return f"""
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#f1f5f3" style="margin:24px 0;border:1px solid {LINE};border-radius:12px;">{cells}
          </table>"""


def render_email(
    title: str,
    paragraphs: list[str],
    *,
    logo_url: str,
    site_url: str,
    sender_name: str,
    button: tuple[str, str] | None = None,
    details: list[tuple[str, str]] | None = None,
    note: str = "",
    show_link: bool = False,
) -> str:
    """Assemble un email complet.

    `button` : (libellé, adresse) ; `details` : lignes (libellé, valeur) ; `note` :
    consigne de sécurité ; `show_link` : répète l'adresse du bouton en clair.
    """
    body = "".join(
        f'<p style="margin:0 0 16px;{FONT}font-size:16px;line-height:26px;color:{INK};">{p}</p>' for p in paragraphs
    )
    if details:
        body += _details(details)
    if button:
        body += _button(*button)
        if show_link:
            body += (
                f'<p style="margin:0 0 16px;{FONT}font-size:13px;line-height:20px;color:{MUTED};">'
                f"Le bouton ne marche pas ? Copiez cette adresse dans votre navigateur :<br>"
                f'<a href="{button[1]}" style="color:{LATERITE};word-break:break-all;">{button[1]}</a></p>'
            )
    if note:
        body += (
            f'<p style="margin:24px 0 0;padding:20px 0 0;border-top:1px solid {LINE};'
            f'{FONT}font-size:14px;line-height:22px;color:{MUTED};">{note}</p>'
        )

    return f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>{title}</title>
</head>
<body style="margin:0;padding:0;background:{PAGE};">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{PAGE}">
    <tr><td align="center" style="padding:32px 12px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:{WIDTH}px;">
        <tr><td bgcolor="{FLEUVE}" align="center" style="padding:28px 24px;border-radius:16px 16px 0 0;">
          <a href="{site_url}" style="text-decoration:none;">
            <img src="{logo_url}" width="200" height="35" alt="{BRAND}" style="display:block;border:0;{FONT}font-size:20px;font-weight:700;color:#ffffff;">
          </a>
        </td></tr>
        <tr><td bgcolor="{LATERITE}" style="height:4px;line-height:4px;font-size:0;">&nbsp;</td></tr>
        <tr><td bgcolor="#ffffff" style="padding:36px 32px;border-radius:0 0 16px 16px;">
          <h1 style="margin:0 0 20px;{FONT}font-size:24px;line-height:32px;font-weight:700;color:{FLEUVE};">{title}</h1>
          {body}
        </td></tr>
        <tr><td align="center" style="padding:24px 16px;">
          <p style="margin:0;{FONT}font-size:13px;line-height:20px;color:{MUTED};">
            <strong>{sender_name}</strong> · Développement web, data et formation<br>
            <a href="{site_url}" style="color:{MUTED};">Voir le site</a> · Email envoyé automatiquement
          </p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""
