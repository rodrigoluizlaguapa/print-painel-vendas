import os
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

URL = "https://storage.googleapis.com/bi-vendas-laguapa/index.html"


def extrair_dados_painel():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 1150})
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(3000)

        dados = page.evaluate("""() => {
            const titulo = document.querySelector('h1, h2')?.innerText?.trim() || 'Painel de Vendas La Guapa';
            const tabela = document.querySelector('table');
            const linhas = [];

            if (tabela) {
                for (const tr of tabela.querySelectorAll('tr')) {
                    const celulas = Array.from(tr.querySelectorAll('th, td')).map(el => el.innerText.trim());
                    if (celulas.length > 0) linhas.push(celulas);
                }
            }
            return { titulo, linhas };
        }""")
        browser.close()
        return dados


def formatar_celula(texto, eh_primeira_coluna=False):
    partes = [p.strip() for p in texto.split('\n') if p.strip()]
    if not partes:
        return ""

    principal = partes[0]
    subtexto = "<br>".join(partes[1:])

    cor = "#1f2937"
    if not eh_primeira_coluna:
        if principal.startswith("+"):
            cor = "#15803d"
        elif principal.startswith("-"):
            cor = "#b91c1c"

    html = f'<div style="font-weight: bold; color: {cor}; font-size: 13px;">{principal}</div>'
    if subtexto:
        html += f'<div style="font-size: 11px; color: #6b7280; margin-top: 2px;">{subtexto}</div>'
    return html


def montar_html(dados):
    linhas = dados["linhas"]
    if not linhas:
        return f"<p>Não foi possível ler a tabela. <a href='{URL}'>Aceda ao painel aqui</a>.</p>"

    cabecalho = linhas[0]
    corpo = linhas[1:]

    ths = ""
    for i, col in enumerate(cabecalho):
        alin = "left" if i == 0 else "center"
        ths += f'<th style="padding: 10px 8px; text-align: {alin}; font-size: 12px; color: #ffffff;">{col}</th>'

    trs_html = ""
    for idx, linha in enumerate(corpo):
        bg = "#f9fafb" if idx % 2 == 1 else "#ffffff"
        tds = ""
        for i, celula in enumerate(linha):
            alinhamento = "left" if i == 0 else "center"
            estilo_td = (
                f"padding: 10px 8px; border-bottom: 1px solid #e5e7eb; "
                f"text-align: {alinhamento}; vertical-align: middle;"
            )
            conteudo = formatar_celula(celula, i == 0)
            tds += f'<td style="{estilo_td}">{conteudo}</td>'
        trs_html += f'<tr style="background-color: {bg};">{tds}</tr>'

    return f"""
    <html>
      <body style="font-family: Arial, Helvetica, sans-serif; color: #1f2937; margin: 0; padding: 16px; background-color: #f3f4f6;">
        <div style="max-width: 800px; margin: 0 auto; background: #ffffff; border-radius: 8px; padding: 20px; border: 1px solid #e5e7eb;">
          <h2 style="color: #881337; margin-top: 0; font-size: 18px;">{dados['titulo']}</h2>

          <table style="width: 100%; border-collapse: collapse; margin-top: 12px;">
            <thead>
              <tr style="background-color: #881337;">
                {ths}
              </tr>
            </thead>
            <tbody>
              {trs_html}
            </tbody>
          </table>

          <div style="margin-top: 20px; text-align: center;">
            <a href="{URL}" style="background-color: #881337; color: #ffffff; padding: 10px 18px; text-decoration: none; border-radius: 6px; font-size: 13px; font-weight: bold;">
              Abrir Painel Completo
            </a>
          </div>
        </div>
      </body>
    </html>
    """


def enviar_email(html_corpo):
    remetente = os.environ["EMAIL_REMETENTE"]
    senha = os.environ["EMAIL_SENHA"]
    destinatario = os.environ["EMAIL_DESTINATARIO"]

    msg = EmailMessage()
    msg["Subject"] = "Painel de Vendas La Guapa - Atualização Diária"
    msg["From"] = remetente
    msg["To"] = destinatario
    msg.set_content(f"Visualize o painel completo em: {URL}")
    msg.add_alternative(html_corpo, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(remetente, senha)
        smtp.send_message(msg)


if __name__ == "__main__":
    print("1. A abrir o painel e a extrair os dados...", flush=True)
    dados = extrair_dados_painel()
    print(f"2. Linhas encontradas na tabela: {len(dados['linhas'])}", flush=True)
    html = montar_html(dados)
    print("3. A enviar e-mail...", flush=True)
    enviar_email(html)
    print("4. E-mail enviado com sucesso!", flush=True)
