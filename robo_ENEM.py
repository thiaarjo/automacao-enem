import os
import sys
import time
import requests
from tqdm import tqdm
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import urllib3

# Desativa avisos de segurança SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# --- CONFIGURAÇÃO ---
PASTA_DOWNLOADS = "Downloads_ENEM"
URL_ALVO = "https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos"

def iniciar_navegador():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    # options.add_argument("--headless") 
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def aceitar_cookies(driver):
    print("🍪 Verificando cookies...")
    try:
        wait = WebDriverWait(driver, 5)
        botao = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(@class, 'btn-accept') or contains(text(), 'Aceitar')]")))
        botao.click()
        print("✅ Cookies aceitos.")
        time.sleep(2) 
    except: 
        print("💨 Banner de cookies não apareceu ou já foi aceito.")

def baixar_arquivo(url, nome_arquivo, pasta_destino):
    if not os.path.exists(pasta_destino):
        os.makedirs(pasta_destino)
    
    caminho = os.path.join(pasta_destino, nome_arquivo)
    
    if os.path.exists(caminho):
        print(f"⚠️  Já existe: {nome_arquivo}")
        return

    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, stream=True, verify=False)
        total = int(r.headers.get('content-length', 0))
        
        with open(caminho, 'wb') as f, tqdm(
            desc=nome_arquivo[:15], 
            total=total, 
            unit='B', 
            unit_scale=True, 
            unit_divisor=1024, 
            leave=False
        ) as bar:
            for chunk in r.iter_content(1024):
                f.write(chunk)
                bar.update(len(chunk))
        print(f"✅ Salvo: {nome_arquivo}")
    except Exception as e:
        print(f"❌ Erro: {e}")

def extrair_metadados(texto_titulo, ano_selecionado):
    texto = texto_titulo.upper()
    
    # --- FILTRO DE ACESSIBILIDADE E VERSÕES ESPECIAIS ---
    # Removemos Laranja e Verde pois geralmente são provas adaptadas (Braille/Libras)
    # Removemos Ampliada/Superampliada para não duplicar conteúdo
    termos_proibidos = ["AMPLIADA", "SUPERAMPLIADA", "LEDOR", "LIBRAS", "VIDEOPROVA", "LARANJA", "VERDE"]
    if any(t in texto for t in termos_proibidos):
        return None, None, False

    # REGRA 1: FILTRO DE TIPO (Só Aplicação Regular)
    if "APLICAÇÃO REGULAR" not in texto and "REGULAR" not in texto:
        return None, None, False
    
    # REGRA 2: IDENTIFICAR DIA
    dia = "DX"
    if "1º DIA" in texto or "PRIMEIRO DIA" in texto: dia = "D1"
    elif "2º DIA" in texto or "SEGUNDO DIA" in texto: dia = "D2"
    else:
        return None, None, False
    
    # REGRA 3: IDENTIFICAR COR (Apenas as padrões)
    cor = "BRANCA"
    cores_possiveis = ["AZUL", "AMARELO", "BRANCO", "ROSA", "CINZA"]
    for c in cores_possiveis:
        if c in texto:
            cor = c
            break
            
    return dia, cor, True

def main():
    driver = iniciar_navegador()
    print(f"🌍 Acessando: {URL_ALVO}")
    driver.get(URL_ALVO)
    aceitar_cookies(driver)
    
    try:
        print("\n🔍 Mapeando anos (Filtrando 2019+)...")
        time.sleep(4) 
        
        # Busca anos >= 2019
        xpath_anos = "//*[string-length(normalize-space(text()))=4 and number(text()) >= 2019]"
        elems = driver.find_elements(By.XPATH, xpath_anos)
        
        anos = {}
        for el in elems:
            try:
                txt = el.text.strip()
                if txt.isdigit() and int(txt) >= 2019:
                    anos[txt] = el
            except: continue

        if not anos: 
            print("❌ Erro: Não encontrei os anos.")
            return

        print("="*40 + "\n 📅 ANOS DISPONÍVEIS \n" + "="*40)
        lista_anos = sorted(list(set(anos.keys())), reverse=True)
        for a in lista_anos: print(f" -> {a}")
        
        escolha_ano = input("\n>>> Escolha o ANO: ").strip()
        
        # Lógica de clique no ano
        elemento_clique = None
        if escolha_ano in lista_anos:
            botoes_ano = driver.find_elements(By.XPATH, f"//*[normalize-space(text())='{escolha_ano}']")
            for b in botoes_ano:
                if b.is_displayed():
                    elemento_clique = b
        
        if elemento_clique:
            print(f"\n📂 Abrindo aba de {escolha_ano}...")
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", elemento_clique)
            time.sleep(1)
            try: elemento_clique.click()
            except: driver.execute_script("arguments[0].click();", elemento_clique)
            
            print("⏳ Carregando...")
            time.sleep(5) 

            print("🔎 Filtrando provas padrão...")
            catalogo_bruto = [] 
            
            links_pdf = driver.find_elements(By.XPATH, "//a[contains(@href, '.pdf')]")
            
            for link in links_pdf:
                if not link.is_displayed(): continue
                url = link.get_attribute("href")
                
                # Tenta ler contexto
                try:
                    titulo_contexto = link.find_element(By.XPATH, "./ancestor::ul/preceding-sibling::*[1]").text
                    if not titulo_contexto:
                        titulo_contexto = link.find_element(By.XPATH, "./ancestor::div/preceding-sibling::*[1]").text
                except: titulo_contexto = ""

                nome_arquivo_url = os.path.basename(url).upper()
                texto_link = link.text.upper()
                
                info_completa = f"{titulo_contexto} {nome_arquivo_url} {texto_link}"
                dia, cor, valido = extrair_metadados(info_completa, escolha_ano)
                
                if valido:
                    tipo_arq = "OUTROS"
                    icone = "❓"
                    pasta_tipo = "Outros"
                    ordem_tipo = 3 # Para ordenação

                    if "GAB" in nome_arquivo_url or "GABARITO" in texto_link:
                        tipo_arq = "GABARITO"
                        icone = "🔑"
                        pasta_tipo = "GABARITOS"
                        ordem_tipo = 2 # Gabaritos ficam depois das provas
                    elif "PROVA" in texto_link or "CADERNO" in texto_link or "PV" in nome_arquivo_url:
                        tipo_arq = "PROVA"
                        icone = "📝"
                        pasta_tipo = "PROVAS"
                        ordem_tipo = 1 # Provas aparecem primeiro
                    
                    # Evita duplicatas de URL
                    ja_existe = any(item['url'] == url for item in catalogo_bruto)
                    if not ja_existe:
                        nome_final = f"ENEM_{escolha_ano}_{dia}_{cor}_{tipo_arq}.pdf"
                        pasta_final = os.path.join(PASTA_DOWNLOADS, escolha_ano, pasta_tipo)
                        
                        catalogo_bruto.append({
                            "display_raw": f"{icone} Dia {dia[-1]} - {cor} [{tipo_arq}]",
                            "nome": nome_final,
                            "url": url,
                            "pasta": pasta_final,
                            "tipo": tipo_arq,
                            "sort_key": (dia, ordem_tipo, cor) # Chave mágica para ordenar
                        })

            if not catalogo_bruto:
                print("⚠️ Nenhuma prova encontrada.")
                return

            # --- CORREÇÃO DA ORGANIZAÇÃO ---
            # 1. Ordena a lista PRIMEIRO
            # A chave organiza por: Dia (D1, D2) -> Tipo (Prova, Gabarito) -> Cor (Alfabetico)
            catalogo_bruto.sort(key=lambda x: x['sort_key'])

            # 2. Gera IDs sequenciais DEPOIS de ordenar
            catalogo_final = []
            for i, item in enumerate(catalogo_bruto, 1):
                item['id'] = i
                catalogo_final.append(item)

            print(f" 📋 CARDÁPIO DE PROVAS ({escolha_ano})")
            
            for item in catalogo_final:
                print(f"[{item['id']:02d}] {item['display_raw']}")
            
            print("="*60)
            print("OPÇÕES: [T]=Tudo | [P]=Só Provas | [G]=Só Gabaritos | [1,2]=Específicos")
            
            selecao = input("\n>>> O que baixar? ").strip().upper()
            
            fila = []
            if selecao == 'T': fila = catalogo_final
            elif selecao == 'P': fila = [x for x in catalogo_final if x['tipo'] == "PROVA"]
            elif selecao == 'G': fila = [x for x in catalogo_final if x['tipo'] == "GABARITO"]
            else:
                try:
                    ids = [int(x.strip()) for x in selecao.split(',') if x.strip().isdigit()]
                    fila = [x for x in catalogo_final if x['id'] in ids]
                except: pass

            if fila:
                print(f"\n📥 Baixando {len(fila)} arquivos...")
                for item in fila:
                    baixar_arquivo(item['url'], item['nome'], item['pasta'])
                print("\n🏁 Finalizado!")
                try: os.startfile(os.path.join(PASTA_DOWNLOADS, escolha_ano))
                except: pass
            else:
                print("Nada selecionado.")

        else:
            print("Ano não encontrado.")

    except Exception as e:
        print(f"Erro: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()