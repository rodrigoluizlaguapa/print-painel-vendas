import calendar
import os
import re
import smtplib
from datetime import datetime
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

URL = "https://storage.googleapis.com/bi-vendas-laguapa/index.html"


def parse_num(texto):
    if not texto:
        return 0.0
    s = re.sub(r"[^\d,.-]", "", texto)
    if not s or s in ("-", ".", ","):
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        partes = s.split(",")
        if len(partes) == 2 and len(partes[1]) == 3:
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    elif "." in s:
        partes = s.split(".")
        if len(partes[-1]) == 3:
            s = s.replace(".", "")
    return float(s)


def fmt_brl(valor, decimais=0):
    if decimais == 0:
        s = f"{valor:,.0f}".replace(",", ".")
    else:
        s = f"{valor:,.{decimais}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def fmt_int(valor):
    return f"{int(round(valor)):,}".replace(",", ".")


def fmt_pct(valor):
    sinal = "+" if valor > 0 else ""
    return f"{sinal}{valor:.1f}%".replace(".", ",")


def cor_variacao(texto):
    t = (texto or "").strip()
    if t.startswith("+"):
        return "#15803d"
    if t.startswith("-"):
        return "#b91c1c"
    return "#64748b"


def extrair_dados_painel():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 1150})
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(3000)

        dados = page.evaluate("""() => {
            const txt = (sel) => document.querySelector(sel)?.innerText?.trim() || '';

            const headerP = txt('.header p');
            const metaTitle = txt('.slide-meta-title');
            const slideTitle = txt('.slide-title') || 'Painel Integrado de Vendas La Guapa';

            // 1. Tabela do Resumo Executivo
            const linhasSlide = [];
            const tabelaSlide = document.querySelector('#tab-slide-executivo .slide-table');
            if (tabelaSlide) {
                for (const tr of tabelaSlide.querySelectorAll('tr')) {
                    const cels = Array.from(tr.querySelectorAll('th, td')).map(el => el.innerText.trim());
                    if (cels.length > 0) linhasSlide.push(cels);
                }
            }

            // 2. KPIs da aba Painel Diário & Mês (D-1 e Forecasts exatos)
            const kpisVendas = Array.from(document.querySelectorAll('#tab-painel-vendas .kpi-card')).map(card => ({
                titulo: card.querySelector('.kpi-title')?.innerText?.trim() || '',
                valor: card.querySelector('.kpi-value')?.innerText?.trim() || '',
                sub: card.querySelector('.kpi-subtext')?.innerText?.trim() || ''
            }));

            // 3. Rodapé da aba Painel Diário & Mês (subcanais Ontem e Mês)
            const footerCells = Array.from(
                document.querySelectorAll('#tab-painel-vendas tfoot tr.footer-row td')
            ).map(td => td.innerText.trim());

            return { headerP, metaTitle, slideTitle, linhasSlide, kpisVendas, footerCells };
        }""")
        browser.close()
        return dados


def parse_par_vs(celula):
    partes = [p.strip() for p in celula.split("\n") if p.strip()]
    pct = partes[0] if partes else "n/d"
    atual, comp = 0.0, 0.0
    if len(partes) > 1 and "vs" in partes[1]:
        p1, p2 = partes[1].split("vs", 1)
        atual = parse_num(p1)
        comp = parse_num(p2)
    return pct, atual, comp


def formatar_celula_exec(texto, eh_primeira_coluna=False):
    partes = [p.strip() for p in texto.split("\n") if p.strip()]
    if not partes:
        return ""
    principal = partes[0]
    subtexto = "<br>".join(partes[1:])
    cor = "#1f2937" if eh_primeira_coluna else cor_variacao(principal)
    if not eh_primeira_coluna and not (principal.startswith("+") or principal.startswith("-")):
        cor = "#0f172a" if principal.lower() != "n/d" else "#64748b"

    html = f'<div style="font-weight: bold; color: {cor}; font-size: 13px;">{principal}</div>'
    if subtexto:
        html += f'<div style="font-size: 11px; color: #6b7280; margin-top: 2px;">{subtexto}</div>'
    return html


def montar_painel_executivo(dados):
    linhas = dados["linhasSlide"]
    if not linhas:
        return "<p>Tabela executiva não encontrada.</p>"

    cabecalho = linhas[0]
    corpo = linhas[1:]

    ths = ""
    for i, col in enumerate(cabecalho):
        alin = "left" if i == 0 else "center"
        ths += (
            f'<th style="padding: 10px 8px; text-align: {alin}; '
            f'font-size: 12px; color: #ffffff;">{col}</th>'
        )

    trs = ""
    for idx, linha in enumerate(corpo):
        bg = "#f9fafb" if idx % 2 == 1 else "#ffffff"
        if "Franquias" in linha[0]:
            bg = "#f0fdf4"
        tds = ""
        for i, celula in enumerate(linha):
            alin = "left" if i == 0 else "center"
            estilo = (
                f"padding: 10px 8px; border-bottom: 1px solid #e5e7eb; "
                f"text-align: {alin}; vertical-align: middle;"
            )
            tds += f'<td style="{estilo}">{formatar_celula_exec(celula, i == 0)}</td>'
        trs += f'<tr style="background-color: {bg};">{tds}</tr>'

    return f"""
    <div style="background: #ffffff; border-radius: 10px; padding: 22px; border: 1px solid #e5e7eb; margin-bottom: 24px;">
      <div style="font-size: 11px; font-weight: bold; color: #b48c36; letter-spacing: 0.8px; text-transform: uppercase;">
        {dados['metaTitle']}
      </div>
      <h2 style="color: #7b1d3a; margin: 4px 0 14px 0; font-size: 19px;">
        {dados['slideTitle']}
      </h2>
      <table style="width: 100%; border-collapse: collapse;">
        <thead>
          <tr style="background-color: #7b1d3a;">{ths}</tr>
        </thead>
        <tbody>{trs}</tbody>
      </table>
    </div>
    """


def montar_painel_operacional(dados):
    linhas = dados["linhasSlide"]
    if len(linhas) < 2:
        return ""

    # Data de corte e calendário
    m_data = re.search(r"Ontem \(D-1\):\s*(\d{2}/\d{2}/\d{4})", dados["headerP"])
    data_corte = m_data.group(1) if m_data else datetime.now().strftime("%d/%m/%Y")
    dt = datetime.strptime(data_corte, "%d/%m/%Y")
    dias_mes = calendar.monthrange(dt.year, dt.month)[1]
    dias_dec = max(1, dt.day)
    dias_rest = max(0, dias_mes - dias_dec)
    pct_mes = (dias_dec / dias_mes) * 100

    def achar_linha(chave):
        for r in linhas[1:]:
            if chave.lower() in r[0].lower():
                return r
        return [""] * 6

    r_tot = achar_linha("Vendas Totais")
    r_balc = achar_linha("Vendas Balcão")
    r_deliv = achar_linha("Vendas Delivery")
    r_sss = achar_linha("Vendas SSS")
    r_trx = achar_linha("Transações")
    r_tm = achar_linha("Ticket médio")

    pct_tot_a1, fat_mtd, fat_a1 = parse_par_vs(r_tot[2])
    pct_tot_m1, _, fat_m1 = parse_par_vs(r_tot[3])
    pct_tot_6x6 = r_tot[4].split("\n")[0] if r_tot[4] else "n/d"
    pct_tot_9x3 = r_tot[5].split("\n")[0] if r_tot[5] else "n/d"

    pct_balc_a1, balc_mtd, balc_a1 = parse_par_vs(r_balc[2])
    pct_balc_m1, _, balc_m1 = parse_par_vs(r_balc[3])

    pct_deliv_a1, deliv_mtd, deliv_a1 = parse_par_vs(r_deliv[2])
    pct_deliv_m1, _, deliv_m1 = parse_par_vs(r_deliv[3])

    pct_sss_a1, _, _ = parse_par_vs(r_sss[2])
    pct_trx_a1, trx_mtd, _ = parse_par_vs(r_trx[2])
    pct_trx_m1, _, _ = parse_par_vs(r_trx[3])
    pct_tm_a1, tm_sem_sub, _ = parse_par_vs(r_tm[2])
    pct_tm_m1, _, _ = parse_par_vs(r_tm[3])

    tm_com_sub = (fat_mtd / trx_mtd) if trx_mtd > 0 else 0.0

    # KPIs D-1 e Forecasts da aba 2
    kpis = dados["kpisVendas"]
    d1_valor = kpis[0]["valor"] if len(kpis) > 0 else "R$ 0,00"
    d1_sub = kpis[0]["sub"] if len(kpis) > 0 else ""
    fat_sem_sub = parse_num(kpis[1]["valor"]) if len(kpis) > 1 else 0.0
    fct_6x6 = parse_num(kpis[2]["valor"]) if len(kpis) > 2 else 0.0
    fct_9x3 = parse_num(kpis[3]["valor"]) if len(kpis) > 3 else 0.0

    # Cálculos Run-Rate
    media_dia_tot = fat_mtd / dias_dec
    proj_tot = media_dia_tot * dias_mes
    var_proj_9x3 = ((proj_tot / fct_9x3) - 1) * 100 if fct_9x3 > 0 else 0.0
    var_proj_6x6 = ((proj_tot / fct_6x6) - 1) * 100 if fct_6x6 > 0 else 0.0
    nec_dia_9x3 = max(0.0, (fct_9x3 - fat_mtd) / dias_rest) if dias_rest > 0 else 0.0

    media_dia_balc = balc_mtd / dias_dec
    proj_balc = media_dia_balc * dias_mes
    media_dia_deliv = deliv_mtd / dias_dec
    proj_deliv = media_dia_deliv * dias_mes

    mix_balc = (balc_mtd / fat_mtd * 100) if fat_mtd > 0 else 0.0
    mix_deliv = (deliv_mtd / fat_mtd * 100) if fat_mtd > 0 else 0.0

    # Subcanais Ontem vs Mês (rodapé aba 2)
    fc = dados["footerCells"]
    nomes_sub = [
        "Presencial",
        "Salão / Totem",
        "VOCEQPAD Balcão",
        "VOCEQPAD Delivery",
        "iFood",
        "99Food",
    ]
    linhas_sub_html = ""
    if len(fc) >= 16:
        for idx, nome in enumerate(nomes_sub):
            d1_txt = fc[1 + idx].replace("\n", " ")
            mes_txt = fc[10 + idx].replace("\n", " ")
            bg = "#f9fafb" if idx % 2 == 1 else "#ffffff"
            linhas_sub_html += f"""
            <tr style="background-color: {bg};">
              <td style="padding: 7px 10px; border-bottom: 1px solid #e5e7eb; font-weight: bold; font-size: 12px;">{nome}</td>
              <td style="padding: 7px 10px; border-bottom: 1px solid #e5e7eb; text-align: right; font-size: 12px;">{d1_txt}</td>
              <td style="padding: 7px 10px; border-bottom: 1px solid #e5e7eb; text-align: right; font-size: 12px;">{mes_txt}</td>
            </tr>
            """

    return f"""
    <div style="background: #ffffff; border-radius: 10px; padding: 22px; border: 1px solid #e5e7eb;">
      <!-- Cabeçalho Operacional -->
      <div style="background-color: #7b1d3a; color: #ffffff; padding: 14px 18px; border-radius: 8px; margin-bottom: 18px;">
        <div style="font-size: 18px; font-weight: bold; color: #f3d58d;">
          Dashboard de Vendas — Visão MTD, D-1 &amp; Run-Rate
        </div>
        <div style="font-size: 11px; color: #f8fafc; margin-top: 4px;">
          Data de corte: <b>{data_corte}</b> &nbsp;|&nbsp; Lojas Próprias (41 lojas + Subsídio) &nbsp;|&nbsp; Mês decorrido: <b>{pct_mes:.1f}%</b>
        </div>
      </div>

      <!-- 1. VISÃO TOTAL -->
      <div style="font-size: 12px; font-weight: bold; color: #7b1d3a; margin-bottom: 8px; text-transform: uppercase;">
        Visão Total (Balcão + Delivery)
      </div>
      <table style="width: 100%; border-collapse: separate; border-spacing: 8px 0; margin: 0 -8px 18px -8px;">
        <tr>
          <td style="width: 34%; border: 1px solid #e2d5c3; border-radius: 6px; vertical-align: top; padding: 0;">
            <div style="background: #7b1d3a; color: #fff; font-size: 11px; font-weight: bold; text-align: center; padding: 6px; border-radius: 5px 5px 0 0;">
              FATURAMENTO MTD
            </div>
            <div style="padding: 12px; text-align: center;">
              <div style="font-size: 20px; font-weight: bold; color: #0f172a;">{fmt_brl(fat_mtd)}</div>
              <div style="font-size: 11px; color: #64748b; margin-bottom: 8px;">Sem subsídio: {fmt_brl(fat_sem_sub)}</div>
              <div style="font-size: 11px; text-align: left; border-top: 1px solid #f1f5f9; padding-top: 6px;">
                vs Forecast 9x3: <b style="color: {cor_variacao(pct_tot_9x3)}; float: right;">{pct_tot_9x3}</b><br>
                vs Forecast 6x6: <b style="color: {cor_variacao(pct_tot_6x6)}; float: right;">{pct_tot_6x6}</b><br>
                vs A-1: <b style="color: {cor_variacao(pct_tot_a1)}; float: right;">{pct_tot_a1}</b><br>
                vs M-1: <b style="color: {cor_variacao(pct_tot_m1)}; float: right;">{pct_tot_m1}</b><br>
                vs SSS A-1: <b style="color: {cor_variacao(pct_sss_a1)}; float: right;">{pct_sss_a1}</b>
              </div>
            </div>
          </td>

          <td style="width: 33%; border: 1px solid #e2d5c3; border-radius: 6px; vertical-align: top; padding: 0;">
            <div style="background: #7b1d3a; color: #fff; font-size: 11px; font-weight: bold; text-align: center; padding: 6px; border-radius: 5px 5px 0 0;">
              TICKET MÉDIO (C/ SUBSÍDIO)
            </div>
            <div style="padding: 12px; text-align: center;">
              <div style="font-size: 20px; font-weight: bold; color: #0f172a;">{fmt_brl(tm_com_sub, 2)}</div>
              <div style="font-size: 11px; color: #64748b; margin-bottom: 8px;">Sem subsídio: {fmt_brl(tm_sem_sub, 2)}</div>
              <div style="font-size: 11px; text-align: left; border-top: 1px solid #f1f5f9; padding-top: 6px;">
                vs A-1 (s/ sub): <b style="color: {cor_variacao(pct_tm_a1)}; float: right;">{pct_tm_a1}</b><br>
                vs M-1 (s/ sub): <b style="color: {cor_variacao(pct_tm_m1)}; float: right;">{pct_tm_m1}</b>
              </div>
            </div>
          </td>

          <td style="width: 33%; border: 1px solid #e2d5c3; border-radius: 6px; vertical-align: top; padding: 0;">
            <div style="background: #7b1d3a; color: #fff; font-size: 11px; font-weight: bold; text-align: center; padding: 6px; border-radius: 5px 5px 0 0;">
              TRAFFIC (TICKETS)
            </div>
            <div style="padding: 12px; text-align: center;">
              <div style="font-size: 20px; font-weight: bold; color: #0f172a;">{fmt_int(trx_mtd)}</div>
              <div style="font-size: 11px; color: #64748b; margin-bottom: 8px;">Pedidos acumulados</div>
              <div style="font-size: 11px; text-align: left; border-top: 1px solid #f1f5f9; padding-top: 6px;">
                vs A-1: <b style="color: {cor_variacao(pct_trx_a1)}; float: right;">{pct_trx_a1}</b><br>
                vs M-1: <b style="color: {cor_variacao(pct_trx_m1)}; float: right;">{pct_trx_m1}</b>
              </div>
            </div>
          </td>
        </tr>
      </table>

      <!-- 2. MIX DE CANAIS -->
      <div style="font-size: 12px; font-weight: bold; color: #7b1d3a; margin-bottom: 8px; text-transform: uppercase;">
        Mix de Canais e Comparativo de Faturamento
      </div>
      <table style="width: 100%; border-collapse: collapse; margin-bottom: 18px; font-size: 12px;">
        <thead>
          <tr style="background-color: #7b1d3a; color: #ffffff;">
            <th style="padding: 8px; text-align: left;">Canal</th>
            <th style="padding: 8px; text-align: right;">Real MTD</th>
            <th style="padding: 8px; text-align: right;">Real M-1</th>
            <th style="padding: 8px; text-align: center;">Var M-1</th>
            <th style="padding: 8px; text-align: right;">Real A-1</th>
            <th style="padding: 8px; text-align: center;">Var A-1</th>
            <th style="padding: 8px; text-align: center;">% Fat</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: bold;">Balcão</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(balc_mtd)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(balc_m1)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold; color: {cor_variacao(pct_balc_m1)};">{pct_balc_m1}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(balc_a1)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold; color: {cor_variacao(pct_balc_a1)};">{pct_balc_a1}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold;">{mix_balc:.1f}%</td>
          </tr>
          <tr style="background-color: #f9fafb;">
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: bold;">Delivery (+ Subsídio)</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(deliv_mtd)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(deliv_m1)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold; color: {cor_variacao(pct_deliv_m1)};">{pct_deliv_m1}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: right;">{fmt_brl(deliv_a1)}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold; color: {cor_variacao(pct_deliv_a1)};">{pct_deliv_a1}</td>
            <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; text-align: center; font-weight: bold;">{mix_deliv:.1f}%</td>
          </tr>
          <tr style="background-color: #efe3cf; font-weight: bold;">
            <td style="padding: 8px;">Total</td>
            <td style="padding: 8px; text-align: right;">{fmt_brl(fat_mtd)}</td>
            <td style="padding: 8px; text-align: right;">{fmt_brl(fat_m1)}</td>
            <td style="padding: 8px; text-align: center; color: {cor_variacao(pct_tot_m1)};">{pct_tot_m1}</td>
            <td style="padding: 8px; text-align: right;">{fmt_brl(fat_a1)}</td>
            <td style="padding: 8px; text-align: center; color: {cor_variacao(pct_tot_a1)};">{pct_tot_a1}</td>
            <td style="padding: 8px; text-align: center;">100,0%</td>
          </tr>
        </tbody>
      </table>

      <!-- 3. PROJEÇÃO RUN-RATE -->
      <div style="font-size: 12px; font-weight: bold; color: #7b1d3a; margin-bottom: 8px; text-transform: uppercase;">
        Projeção de Faturamento até o Fim do Mês (Run-Rate MTD)
      </div>
      <table style="width: 100%; border-collapse: collapse; margin-bottom: 18px; font-size: 12px; border: 1px solid #e2d5c3;">
        <tr style="background-color: #7b1d3a; color: #ffffff;">
          <th style="padding: 8px; width: 32%;">PREMISSAS</th>
          <th style="padding: 8px; width: 34%;">PROJEÇÃO FIM DO MÊS</th>
          <th style="padding: 8px; width: 34%;">PROJEÇÃO POR CANAL</th>
        </tr>
        <tr>
          <td style="padding: 10px; vertical-align: top; border-right: 1px solid #e2d5c3; line-height: 1.7;">
            Data de corte: <b style="float: right;">{data_corte}</b><br>
            Dias decorridos: <b style="float: right;">{dias_dec} / {dias_mes}</b><br>
            Dias restantes: <b style="float: right;">{dias_rest}</b><br>
            Faturamento MTD: <b style="float: right;">{fmt_brl(fat_mtd)}</b><br>
            Média diária MTD: <b style="float: right;">{fmt_brl(media_dia_tot)}</b>
          </td>
          <td style="padding: 10px; vertical-align: top; border-right: 1px solid #e2d5c3; line-height: 1.7;">
            <div style="font-size: 19px; font-weight: bold; text-align: center; color: #0f172a; margin-bottom: 6px;">
              {fmt_brl(proj_tot)}
            </div>
            Forecast 9x3: <b style="float: right;">{fmt_brl(fct_9x3)}</b><br>
            Var proj vs 9x3: <b style="float: right; color: {cor_variacao(fmt_pct(var_proj_9x3))};">{fmt_pct(var_proj_9x3)}</b><br>
            Forecast 6x6: <b style="float: right;">{fmt_brl(fct_6x6)}</b><br>
            Var proj vs 6x6: <b style="float: right; color: {cor_variacao(fmt_pct(var_proj_6x6))};">{fmt_pct(var_proj_6x6)}</b><br>
            Média/dia nec. 9x3: <b style="float: right;">{fmt_brl(nec_dia_9x3)}</b>
          </td>
          <td style="padding: 10px; vertical-align: top; line-height: 1.7;">
            <b>Balcão</b><br>
            Média/dia: {fmt_brl(media_dia_balc)} &nbsp;|&nbsp; Proj: <b>{fmt_brl(proj_balc)}</b><br><br>
            <b>Delivery (+ Subsídio)</b><br>
            Média/dia: {fmt_brl(media_dia_deliv)} &nbsp;|&nbsp; Proj: <b>{fmt_brl(proj_deliv)}</b>
          </td>
        </tr>
      </table>

      <!-- 4. FECHAMENTO DE ONTEM (D-1) & SUBCANAIS -->
      <div style="font-size: 12px; font-weight: bold; color: #7b1d3a; margin-bottom: 8px; text-transform: uppercase;">
        Fechamento de Ontem ({data_corte}) &amp; Subcanais (Sem Subsídio)
      </div>
      <div style="background-color: #f0f9ff; border: 1px solid #bae6fd; border-radius: 6px; padding: 10px 14px; margin-bottom: 10px; font-size: 12px; color: #0c4a6e;">
        <b>Ontem (D-1):</b> {d1_valor} &nbsp;|&nbsp; {d1_sub}
      </div>
      <table style="width: 100%; border-collapse: collapse; font-size: 12px;">
        <thead>
          <tr style="background-color: #1e293b; color: #ffffff;">
            <th style="padding: 7px 10px; text-align: left;">Subcanal</th>
            <th style="padding: 7px 10px; text-align: right;">Ontem (D-1)</th>
            <th style="padding: 7px 10px; text-align: right;">Mês Acumulado</th>
          </tr>
        </thead>
        <tbody>{linhas_sub_html}</tbody>
      </table>
    </div>
    """


def montar_email_completo(dados):
    painel_1 = montar_painel_executivo(dados)
    painel_2 = montar_painel_operacional(dados)

    return f"""
    <html>
      <body style="font-family: Arial, Helvetica, sans-serif; color: #1f2937; margin: 0; padding: 16px; background-color: #f3f4f6;">
        <div style="max-width: 860px; margin: 0 auto;">
          {painel_1}
          {painel_2}
          <div style="margin-top: 20px; text-align: center;">
            <a href="{URL}" style="background-color: #7b1d3a; color: #ffffff; padding: 11px 22px; text-decoration: none; border-radius: 6px; font-size: 13px; font-weight: bold;">
              Abrir Painel Interativo Completo
            </a>
          </div>
        </div>
      </body>
    </html>
    """


def enviar_email(html_corpo, data_corte):
    remetente = os.environ["EMAIL_REMETENTE"]
    senha = os.environ["EMAIL_SENHA"]
    destinatario = os.environ["EMAIL_DESTINATARIO"]

    msg = EmailMessage()
    msg["Subject"] = f"Painel de Vendas La Guapa - {data_corte}"
    msg["From"] = remetente
    msg["To"] = destinatario
    msg.set_content(f"Visualize o painel completo em: {URL}")
    msg.add_alternative(html_corpo, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(remetente, senha)
        smtp.send_message(msg)


if __name__ == "__main__":
    print("1. Abrindo o painel e extraindo os dados...", flush=True)
    dados = extrair_dados_painel()
    m_data = re.search(r"Ontem \(D-1\):\s*(\d{2}/\d{2}/\d{4})", dados["headerP"])
    data_corte = m_data.group(1) if m_data else "Atualização Diária"
    print(f"2. Data de corte detectada: {data_corte}", flush=True)
    html = montar_email_completo(dados)
    print("3. Enviando e-mail com os dois painéis...", flush=True)
    enviar_email(html, data_corte)
    print("4. E-mail enviado com sucesso!", flush=True)
