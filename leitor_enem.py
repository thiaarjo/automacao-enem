import sqlite3
import os
import re
import fitz  # PyMuPDF
from tqdm import tqdm

# --- CONFIGURAÇÃO ---
PASTA_ENTRADA = "ENEM_Limpo"
ARQUIVO_BANCO = "banco_enem.db"

def conectar_banco():
    conn = sqlite3.connect(ARQUIVO_BANCO)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS questoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ano INTEGER,
            dia TEXT,
            numero INTEGER,
            materia TEXT,
            enunciado TEXT,
            alt_a TEXT,
            alt_b TEXT,
            alt_c TEXT,
            alt_d TEXT,
            alt_e TEXT,
            gabarito TEXT, 
            texto_completo TEXT,
            arquivo_origem TEXT
        )
    ''')
    conn.commit()
    return conn

# 1. LEITURA DE BLOCOS

def extrair_blocos_ordenados(caminho_pdf):
    doc = fitz.open(caminho_pdf)
    blocos_finais = []
    
    tem_texto = False
    
    for i, pagina in enumerate(doc):
        width = pagina.rect.width
        height = pagina.rect.height
        
        # Pega blocos brutos
        blocos = pagina.get_text("blocks")
        if blocos: tem_texto = True
        
        # Filtra Cabeçalhos/Rodapés (Margem de segurança)
        blocos_validos = [b for b in blocos if b[1] > 50 and b[3] < (height - 50)]
        
        coluna_esq = [b for b in blocos_validos if b[0] < (width / 2)]
        coluna_dir = [b for b in blocos_validos if b[0] >= (width / 2)]
        
        coluna_esq.sort(key=lambda b: b[1])
        coluna_dir.sort(key=lambda b: b[1])
        
        for b in coluna_esq: blocos_finais.append({"texto": b[4], "tipo": b[6]})
        for b in coluna_dir: blocos_finais.append({"texto": b[4], "tipo": b[6]})
    
    doc.close()
    
    if not tem_texto:
        print(f"      [ERRO CRÍTICO] O PDF parece ser uma IMAGEM (sem texto selecionável).")
    
    return blocos_finais

# 2. CLASSIFICAÇÃO

def classificar_materia(numero, dia, lingua_atual="LINGUA_INGLESA"):
    n = int(numero)
    if dia == "D1":
        if 1 <= n <= 5: return lingua_atual
        if 6 <= n <= 45: return "LINGUAGENS_CODIGOS"
        if 46 <= n <= 90: return "CIENCIAS_HUMANAS"
    elif dia == "D2":
        if 91 <= n <= 135: return "CIENCIAS_NATUREZA"
        if 136 <= n <= 180: return "MATEMATICA"
    return "GERAL"

# 3. PROCESSAMENTO

def processar_prova(caminho_arquivo, dia, ano, conn):
    arquivo_origem = os.path.basename(caminho_arquivo)
    print(f"   📖 Lendo Prova ({dia}): {arquivo_origem}")
    
    blocos = extrair_blocos_ordenados(caminho_arquivo)
    
    questoes = []
    q_atual = None
    estado = "BUSCANDO"
    
    # Regex para achar a questão (Aceita espaços extras)
    re_inicio_q = re.compile(r'\s*(?:QUESTÃO|QUESTAO)\s+(\d{1,3})', re.IGNORECASE)
    
    lingua_atual = "LINGUA_INGLESA"
    
    # Contadores
    detectadas = 0
    salvas = 0
    ignoradas_img = 0
    
    def salvar_questao():
        nonlocal detectadas, ignoradas_img, salvas
        if q_atual:
            detectadas += 1
            if q_atual['tem_imagem']:
                ignoradas_img += 1
            else:
                # Validação final: Salva mesmo sem alternativas para diagnóstico, 
                # mas o ideal é ter pelo menos algo no enunciado
                if len(q_atual['enunciado']) > 5:
                    questoes.append(q_atual)
                    salvas += 1

    for bloco in blocos:
        texto = bloco['texto'].replace('\n', ' ').strip()
        tipo_bloco = bloco['tipo'] # 0=Texto, 1=Imagem
        
        # --- LIMPEZA DE HEADER SUJO (Caso específico do seu log) ---
        if "ENEM2025" in texto: continue
        if "ENEM" in texto and len(texto) < 15: continue
        if "*AZUL*" in texto: continue

        if tipo_bloco == 1:
            if q_atual: q_atual['tem_imagem'] = True
            continue

        if not texto: continue

        # Detector de Idioma
        if "OPÇÃO INGLÊS" in texto.upper() or "(INGLÊS)" in texto.upper(): lingua_atual = "LINGUA_INGLESA"
        elif "OPÇÃO ESPANHOL" in texto.upper() or "(ESPANHOL)" in texto.upper(): lingua_atual = "LINGUA_ESPANHOLA"

        # --- 1. INÍCIO DE QUESTÃO ---
        match = re_inicio_q.search(texto)
        if match:
            salvar_questao() # Salva a anterior
            
            numero_lido = int(match.group(1))
            numero_real = numero_lido
            if dia == "D2" and numero_lido <= 90: numero_real += 90
            
            if 1 <= numero_real <= 180:
                q_atual = {
                    "numero": numero_real,
                    "materia": classificar_materia(numero_real, dia, lingua_atual),
                    "enunciado": "",
                    "alternativas": {},
                    "ano": ano,
                    "dia": dia,
                    "tem_imagem": False
                }
                estado = "ENUNCIADO"
                # Limpa o texto "QUESTÃO 01" do início
                texto = re.sub(re_inicio_q, '', texto).strip()

        if q_atual is None: continue

        # --- 2. ALTERNATIVAS (AJUSTE CRÍTICO AQUI) ---
        # O Regex agora aceita: 
        # A) Texto
        # A. Texto
        # A - Texto
        # A Texto (Apenas espaço - caso do seu arquivo 2025)
        
        # Explicação do Regex:
        # (?:\s|^)   -> Começo da linha ou espaço antes
        # ([A-E])    -> A letra A, B, C, D ou E
        # (?:[\)\.\-]|\s+) -> Seguido de: parentese, ponto, traço OU ESPAÇOS
        # (?=\s|$)   -> Lookahead para garantir que não pegue "A" no meio de "CASA"
        
        pedacos = re.split(r'(?:\s|^)([A-E])(?:[\)\.\-]|\s+)', texto)
        
        if len(pedacos) > 1:
            # O índice 0 é o texto antes da primeira alternativa (resto do enunciado)
            texto_ant = pedacos[0].strip()
            if texto_ant:
                if estado == "ENUNCIADO": q_atual['enunciado'] += " " + texto_ant
                elif estado.startswith("ALT_"): 
                    letra = estado.split("_")[1]
                    q_atual['alternativas'][letra] += " " + texto_ant
            
            # Os pedaços vêm em pares: [Letra, Texto, Letra, Texto...]
            i = 1
            while i < len(pedacos):
                letra = pedacos[i].upper()
                if i + 1 < len(pedacos):
                    conteudo = pedacos[i+1].strip()
                    if letra in "ABCDE":
                        q_atual['alternativas'][letra] = conteudo
                        estado = f"ALT_{letra}"
                i += 2
            continue

        # --- 3. CONTINUAÇÃO ---
        if estado == "ENUNCIADO": q_atual['enunciado'] += " " + texto
        elif estado.startswith("ALT_"):
            letra = estado.split("_")[1]
            q_atual['alternativas'][letra] += " " + texto

    salvar_questao()

    if not questoes:
        print(f"      ⚠️ ALERTA: Nenhuma questão salva. (Detectadas: {detectadas})")
        return 0

    cursor = conn.cursor()
    cursor.execute("DELETE FROM questoes WHERE arquivo_origem = ?", (arquivo_origem,))
    
    count = 0
    questoes.sort(key=lambda x: x['numero'])
    
    for q in questoes:
        alts = q['alternativas']
        
        # Validação: Pelo menos A e B para ser útil
        if not alts.get('A') or not alts.get('B'): 
            # print(f"      [AVISO] Q{q['numero']} incompleta (sem alternativas).")
            continue

        cursor.execute("""
            INSERT INTO questoes 
            (ano, dia, numero, materia, enunciado, alt_a, alt_b, alt_c, alt_d, alt_e, arquivo_origem)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            q['ano'], q['dia'], q['numero'], q['materia'], q['enunciado'].strip(),
            alts.get('A','').strip(), alts.get('B','').strip(), alts.get('C','').strip(), 
            alts.get('D','').strip(), alts.get('E','').strip(), arquivo_origem
        ))
        count += 1
        
    conn.commit()
    print(f"      -> {count} questões salvas (Texto Puro).")
    return count

# 4. GABARITO (SEM ALTERAÇÕES)

def processar_gabarito(caminho_arquivo, dia, ano, conn):
    print(f"   Keys Processando Gabarito: {os.path.basename(caminho_arquivo)}...")
    doc = fitz.open(caminho_arquivo)
    texto = ""
    for pag in doc: texto += pag.get_text()
    doc.close()
    
    texto = texto.upper().replace('\n', ' ').replace('  ', ' ')
    matches = re.findall(r'\b(\d{1,3})\s*([A-E])\b', texto)
    
    cursor = conn.cursor()
    atualizados = 0
    gabarito_map = {} 
    
    for m in matches:
        num = int(m[0])
        letra = m[1]
        if dia == "D2" and num <= 90: num += 90
        if num not in gabarito_map: gabarito_map[num] = []
        gabarito_map[num].append(letra)
    
    for num, letras in gabarito_map.items():
        if 1 <= num <= 180:
            if len(letras) == 1:
                cursor.execute('UPDATE questoes SET gabarito = ? WHERE ano = ? AND dia = ? AND numero = ?', (letras[0], ano, dia, num))
                atualizados += cursor.rowcount
            elif len(letras) >= 2: 
                cursor.execute("UPDATE questoes SET gabarito = ? WHERE ano = ? AND dia = ? AND numero = ? AND materia = 'LINGUA_INGLESA'", (letras[0], ano, dia, num))
                c1 = cursor.rowcount
                cursor.execute("UPDATE questoes SET gabarito = ? WHERE ano = ? AND dia = ? AND numero = ? AND materia = 'LINGUA_ESPANHOLA'", (letras[1], ano, dia, num))
                c2 = cursor.rowcount
                atualizados += (c1 + c2)
            
    conn.commit()
    print(f"      -> {atualizados} gabaritos vinculados.")
    return atualizados

# MAIN

def main():
    if not os.path.exists(PASTA_ENTRADA): return print("❌ Pasta vazia.")
    conn = conectar_banco()
    print("🚀 INICIANDO LEITURA (REGEX AJUSTADO 2025)...\n")

    arquivos_prova = []
    arquivos_gabarito = []

    for root, dirs, files in os.walk(PASTA_ENTRADA):
        for arquivo in files:
            if not arquivo.endswith(".pdf"): continue
            caminho = os.path.join(root, arquivo)
            match = re.search(r'ENEM_(\d{4})_(D\d)', arquivo)
            if match:
                dados = {'caminho': caminho, 'ano': int(match.group(1)), 'dia': match.group(2)}
                if "GABARITO" in arquivo.upper(): arquivos_gabarito.append(dados)
                else: arquivos_prova.append(dados)

    if arquivos_prova:
        arquivos_prova.sort(key=lambda x: (x['ano'], x['dia']))
        for item in arquivos_prova:
            processar_prova(item['caminho'], item['dia'], item['ano'], conn)

    if arquivos_gabarito:
        print("")
        for item in arquivos_gabarito:
            processar_gabarito(item['caminho'], item['dia'], item['ano'], conn)

    conn.close()
    print("\n✅ Leitura finalizada.")

if __name__ == "__main__":
    main()