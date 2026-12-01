import os
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

URL = "https://storage.googleapis.com/bi-vendas-laguapa/index.html"
ARQUIVO_SAIDA = "painel_vendas.png"

def tirar_print():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # 1. Largura menor (1280) remove as bordas brancas excessivas
        # 2. device_scale_factor=2 dobra a nitidez (qualidade Retina/HD)
        page = browser.new_page(
            viewport={"width": 1280, "height": 1150},
            device_scale_factor=2
        )
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(3000)
        
        # full_page=False foca apenas no topo + tabela inteira (sem o gráfico de baixo)
        page.screenshot(path=ARQUIVO_SAIDA, full_page=False)
        browser.close()

def enviar_email():
    remetente = os.environ["EMAIL_REMETENTE"]
    senha = os.environ["EMAIL_SENHA"]
    destinatario = os.environ["EMAIL_DESTINATARIO"]

    msg = EmailMessage()
    msg["Subject"] = "Painel de Vendas La Guapa - Atualização Diária"
    msg["From"] = remetente
    msg["To"] = destinatario
    msg.set_content("Segue em anexo o print atualizado do painel de vendas.")

    with open(ARQUIVO_SAIDA, "rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="image",
            subtype="png",
            filename=ARQUIVO_SAIDA
        )

    # Exemplo configurado para Gmail (para Outlook/Office365 use smtp.office365.com porta 587)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(remetente, senha)
        smtp.send_message(msg)

if __name__ == "__main__":
    tirar_print()
    enviar_email()
