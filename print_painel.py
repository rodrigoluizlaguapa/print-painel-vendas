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

        # Extrai título principal, subtítulo e todas as linhas da tabela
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

    # Define cor para variações positivas/negativas
    cor = "#1f2937"
    if not eh_primeira_coluna:
        if principal.startswith("+"):
            cor = "#15803d"  # Verde
        elif principal.startswith("-"):
            cor = "#b91c1c"  # Vermelho

    html = f'<div style="font-weight: bold; color: {cor}; font-size: 13px;">{principal}</div>'
    if subtexto:
        html += f'<div style="font-size: 11px; color: #6b7280; margin-top: 2px;">{subtexto}</div>'
    return html

def montar_html(dados):
    linhas = dados["linhas"]
    if not linhas:
        return f"<p>Não foi possível ler a tabela. <a href='{URL}'>Acesse o painel aqui</a>.</p>"

    cabecalho = linhas[0]
    corpo = linhas[1:]

    ths = "".join(
        f'<th style="padding: 10px 8px; text-align: {"left" if i == 0 else "center"}; font-size: 12px; color: #ffffff;">{col}</th>'
        for i, col in enumerate(cabecalho)
    )

    trs_html = ""
    for idx, linha in enumerate(corpo):
        bg = "#f9fafb" if idx % 2 == 1 else "#ffffff"
        tds = ""
        for i, celula in enumerate(linha):
            alinhamento = "left" if i == 0 else "center"
            for i, celula in enumerate(linha):
            alinhamento = "left" if i == 0 else "center"
            estilo_td = (
                f"padding: 10px 8px; border-bottom: 1px solid #e5e7eb; "
                f"text-align: {alinhamento}; vertical-align: middle;"
            )
            conteudo = formatar_celula(celula, i == 0)
            tds += f'<td style="{estilo_td}">{conteudo}</td>'
