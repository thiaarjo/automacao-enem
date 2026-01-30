import sqlite3
import requests
import json
import pandas as pd
import os
import time
import re
from datetime import datetime

# --- CONFIGURAÇÕES ---
WEBHOOK_URL_N8N = "http://localhost:5678/webhook/gerador-enem" 

ARQUIVO_BANCO = "banco_enem.db"
ARQUIVO_SAIDA = f"Simulado_IA_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

def conectar_banco():
    if not os.path.exists(ARQUIVO_BANCO):
        print(f"❌ Erro: {ARQUIVO_BANCO} não encontrado.")
        return None
    return sqlite3.connect(ARQUIVO_BANCO)

def limpar_texto_excel(texto):
    if not isinstance(texto, str): return str(texto) if texto else ""
    return re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]', '', texto).strip()

def obter_codigo_conteudo(materia):
    mapa = { "LINGUAGENS_CODIGOS": "LC", "CIENCIAS_HUMANAS": "CH", "CIENCIAS_NATUREZA": "CN", 
             "MATEMATICA": "MT", "LINGUA_INGLESA": "LI", "LINGUA_ESPANHOLA": "LE" }
    return mapa.get(materia, "GERAL")

# 1. TRATAMENTO (NORMALIZAÇÃO)

def normalizar_resposta_n8n(resposta):
    lista_final = []
    
    # Se já for lista, usa direto
    if isinstance(resposta, list):
        lista_final = resposta
    # Se for dicionário, tenta achar a questão ou lista dentro
    elif isinstance(resposta, dict):
        if "enunciado" in resposta:
            lista_final = [resposta]
        else:
            for chave in ['data', 'output', 'json', 'questoes']:
                if chave in resposta and isinstance(resposta[chave], list):
                    lista_final = resposta[chave]
                    break
            if not lista_final:
                for valor in resposta.values():
                    if isinstance(valor, list):
                        lista_final = valor
                        break

    # Limpeza final
    questoes_validas = []
    for item in lista_final:
        if isinstance(item, dict) and "json" in item and isinstance(item["json"], dict):
            item = item["json"]
        if isinstance(item, dict) and ("enunciado" in item or "alternativas" in item):
            questoes_validas.append(item)
            
    return questoes_validas

# 2. BUSCA E COMUNICAÇÃO (MODO LOOP ATIVADO 🔄)

def buscar_exemplos_estilo(materia, qtd):
    """Pega questões aleatórias para ensinar o estilo."""
    conn = conectar_banco()
    if not conn: return []
    cursor = conn.cursor()
    
    # Pega apenas 1 ou 2 exemplos por vez para não lotar a memória da IA
    qtd_ajustada = min(qtd, 2) 
    
    print(f"\n🔍 Selecionando {qtd_ajustada} exemplos de '{materia}' para estilo...")
    query = """
        SELECT enunciado, alt_a, alt_b, alt_c, alt_d, alt_e, gabarito 
        FROM questoes 
        WHERE materia = ? 
        ORDER BY RANDOM() LIMIT ?
    """
    cursor.execute(query, (materia, qtd_ajustada))
    
    exemplos = []
    for row in cursor.fetchall():
        exemplos.append({
            "enunciado": row[0],
            "alternativas": {"A": row[1], "B": row[2], "C": row[3], "D": row[4], "E": row[5]},
            "gabarito": row[6]
        })
    conn.close()
    return exemplos

def solicitar_questoes_ia(exemplos, materia, tema, qtd_total):
    """
    ESTRATÉGIA LOOP: Pede 1 questão por vez para garantir a quantidade exata.
    """
    tema_final = tema if tema else f"Geral de {materia}"
    todas_questoes = []
    
    print(f"\n🚀 Iniciando produção de {qtd_total} questões sobre '{tema_final}'...")
    print(f"ℹ️  Modo: Geração Individual (Uma por uma para garantir qualidade)")

    # LOOP: Faz uma chamada para cada questão pedida
    for i in range(qtd_total):
        print(f"\n⚡ Gerando questão {i+1} de {qtd_total}...")
        
        # Pede apenas 1 questão por vez no payload
        payload = { 
            "materia": materia, 
            "tema": tema_final, 
            "qtd": 1,  # <--- O SEGREDO ESTÁ AQUI
            "exemplos": exemplos 
        }
        
        try:
            # Envia para o n8n
            resp = requests.post(WEBHOOK_URL_N8N, json=payload, timeout=60)
            
            if resp.status_code == 200:
                # Normaliza e pega a questão
                novas = normalizar_resposta_n8n(resp.json())
                if novas:
                    print(f"   ✅ Questão {i+1} recebida com sucesso!")
                    todas_questoes.extend(novas)
                else:
                    print(f"   ⚠️ A IA respondeu mas não veio questão válida. Tentando próxima...")
            else:
                print(f"   ❌ Erro no n8n (Status {resp.status_code}). Pulinho para próxima.")
                
            # Pequena pausa para não engasgar o servidor local
            time.sleep(1) 
            
        except Exception as e:
            print(f"   ❌ Falha de conexão na questão {i+1}: {e}")

    return todas_questoes

# 3. INTERFACE E EXCEL

def menu_materias():
    print(" 🤖 FÁBRICA DE QUESTÕES (MODO LOOP INFALÍVEL)")
    opcoes = { "1": "LINGUAGENS_CODIGOS", "2": "CIENCIAS_HUMANAS", "3": "CIENCIAS_NATUREZA", 
               "4": "MATEMATICA", "5": "LINGUA_INGLESA", "6": "LINGUA_ESPANHOLA" }
    for k, v in opcoes.items(): print(f"[{k}] {v.replace('_', ' ').title()}")
    return opcoes.get(input(">>> Escolha a matéria base: ").strip())

def gerar_excel(novas_questoes, materia):
    if not novas_questoes:
        print("\n⚠️ Nenhuma questão foi gerada. Verifique o n8n.")
        return

    print(f"\n💾 Consolidando {len(novas_questoes)} questões no Excel...")
    dados_objetivas = []
    cod_conteudo = obter_codigo_conteudo(materia)
    nome_conteudo = materia.replace("LINGUA_", "Língua ").replace("_", " ").title()
    timestamp = int(time.time())

    for i, q in enumerate(novas_questoes):
        # Código único sequencial
        cod_questao = f"IA_{cod_conteudo}_{timestamp}_{i+1}"
        
        enunciado = limpar_texto_excel(q.get('enunciado', ''))
        justificativa = limpar_texto_excel(q.get('justificativa', ''))
        gabarito = str(q.get('gabarito', '')).upper().strip()
        
        alts = q.get('alternativas', {})
        if not isinstance(alts, dict):
            alts = { "A": q.get('alternativa_a',''), "B": q.get('alternativa_b',''), "C": q.get('alternativa_c',''), 
                     "D": q.get('alternativa_d',''), "E": q.get('alternativa_e','') }

        for letra in ['A', 'B', 'C', 'D', 'E']:
            txt = limpar_texto_excel(alts.get(letra, ''))
            dados_objetivas.append({
                "COD_ULTIMO_NIVEL_CONTEUDO": cod_conteudo,
                "NOME_ULTIMO_NIVEL_CONTEUDO": nome_conteudo,
                "COD_QUESTAO": cod_questao,
                "TIPO_QUESTAO": "o",
                "NIVEL_QUESTAO": q.get('nivel', 'Médio'),
                "JUSTIFICATIVA": justificativa,
                "ENUNCIADO": enunciado,
                "DESC_ALTERNATIVA": txt if txt else "(Vazio)",
                "ALTER_CORRETA": 'S' if letra == gabarito else 'N',
                "CAMPOS_CUSTOMIZADOS": "Origem: IA"
            })

    df_obj = pd.DataFrame(dados_objetivas)
    df_disc = pd.DataFrame(columns=["COD_QUESTAO", "ENUNCIADO", "TIPO_RESPOSTA", "TAMANHO_RESPOSTA", "IMPRIMIR_PAUTA"])

    try:
        with pd.ExcelWriter(ARQUIVO_SAIDA, engine='openpyxl') as writer:
            df_obj.to_excel(writer, sheet_name='questoes_objetivas', index=False)
            df_disc.to_excel(writer, sheet_name='questoes_discursivas', index=False)
        print(f"✅ SUCESSO! Arquivo salvo em: {os.path.abspath(ARQUIVO_SAIDA)}")
    except Exception as e:
        print(f"❌ Erro ao salvar Excel: {e}")

def main():
    materia = menu_materias()
    if not materia: return
    tema = input("🎯 Tema [Ex: Analise Combinatoria]: ").strip()
    
    # Perguntas simplificadas
    qtd_gerar = int(input("✨ Quantas questões criar: ") or "3")
    
    # Busca apenas 2 exemplos para referência leve
    exemplos = buscar_exemplos_estilo(materia, qtd=2)
    
    # Chama o Loop
    questoes_finais = solicitar_questoes_ia(exemplos, materia, tema, qtd_gerar)
    
    if questoes_finais:
        gerar_excel(questoes_finais, materia)

if __name__ == "__main__":
    main()