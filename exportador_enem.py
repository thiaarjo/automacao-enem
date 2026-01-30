import sqlite3
import pandas as pd
import os
import re
import time
from datetime import datetime

# --- CONFIGURAÇÃO ---
ARQUIVO_BANCO = "banco_enem.db"
# Gera nome dinâmico ex: "Exportacao_ProvaFacil_20250129_1630.xlsx"
ARQUIVO_SAIDA = f"Exportacao_ProvaFacil_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

def limpar_texto_excel(texto):
    """
    Remove caracteres invisíveis que travam o Excel (ASCII 0-31),
    mas mantém o que é útil: Tab (9), Enter (10) e Carriage Return (13).
    """
    if not isinstance(texto, str):
        return str(texto) if texto is not None else ""
    
    # Remove caracteres de controle estranhos, mantendo quebras de linha
    texto_limpo = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]', '', texto)
    return texto_limpo.strip()

def gerar_codigo_conteudo(materia):
    mapa = {
        "LINGUAGENS_CODIGOS": "LC",
        "CIENCIAS_HUMANAS": "CH",
        "CIENCIAS_NATUREZA": "CN",
        "MATEMATICA": "MT",
        "LINGUA_INGLESA": "LI",
        "LINGUA_ESPANHOLA": "LE"
    }
    return mapa.get(materia, "GERAL")

def main():
    if not os.path.exists(ARQUIVO_BANCO):
        print(f"❌ Banco '{ARQUIVO_BANCO}' não encontrado.")
        return

    print("📊 Lendo dados do banco...")
    conn = sqlite3.connect(ARQUIVO_BANCO)
    
    # Pega tudo do banco
    query = "SELECT * FROM questoes ORDER BY ano, dia, numero"
    try:
        df_db = pd.read_sql_query(query, conn)
    except Exception as e:
        print(f"❌ Erro ao ler banco de dados: {e}")
        conn.close()
        return
    
    conn.close()

    if df_db.empty:
        print("⚠️ O banco está vazio! Rode o leitor_enem.py primeiro.")
        return

    print(f"   -> {len(df_db)} questões carregadas.")
    print("🧹 Higienizando textos para o Excel...")

    dados_exportacao = []
    
    for index, row in df_db.iterrows():
        cod_conteudo = gerar_codigo_conteudo(row['materia'])
        # Ajuste no nome para ficar bonito no Excel
        nome_conteudo = row['materia'].replace("LINGUA_", "Língua ").replace("_", " ").title()
        
        # --- AJUSTE DE IDIOMA (Sufixo no código) ---
        sufixo = ""
        if row['materia'] == 'LINGUA_INGLESA': sufixo = "_ING"
        elif row['materia'] == 'LINGUA_ESPANHOLA': sufixo = "_ESP"
        
        # Ex: ENEM_2023_1_LI_ING
        cod_questao = f"ENEM_{row['ano']}_{row['numero']}_{cod_conteudo}{sufixo}"
        
        # --- LIMPEZA DOS CAMPOS ---
        enunciado = limpar_texto_excel(row['enunciado'])
        gabarito = str(row['gabarito']).strip().upper() if row['gabarito'] else ""
        
        alternativas = [
            ('A', row['alt_a']),
            ('B', row['alt_b']),
            ('C', row['alt_c']),
            ('D', row['alt_d']),
            ('E', row['alt_e'])
        ]

        # Verifica se tem alternativas válidas
        tem_alternativa = any(txt and str(txt).strip() for _, txt in alternativas)
        if not tem_alternativa:
            # Pula questão se estiver totalmente vazia de alternativas (segurança)
            continue

        # Cria as 5 linhas por questão (Padrão Prova Fácil)
        for letra, texto_alt in alternativas:
            eh_correta = 'S' if letra == gabarito else 'N'
            
            # Limpa o texto da alternativa
            texto_alt_limpo = limpar_texto_excel(texto_alt)
            
            # Se a alternativa estiver vazia, coloca um placeholder
            if not texto_alt_limpo: 
                texto_alt_limpo = "(Texto não detectado ou imagem)"

            dados_exportacao.append({
                "COD_ULTIMO_NIVEL_CONTEUDO": cod_conteudo,
                "NOME_ULTIMO_NIVEL_CONTEUDO": nome_conteudo,
                "COD_QUESTAO": cod_questao,
                "TIPO_QUESTAO": "o",
                "NIVEL_QUESTAO": "Médio",
                "JUSTIFICATIVA": "",
                "ENUNCIADO": enunciado,
                "DESC_ALTERNATIVA": texto_alt_limpo,
                "ALTER_CORRETA": eh_correta,
                "CAMPOS_CUSTOMIZADOS": f"Ano: {row['ano']}; Dia: {row['dia']}"
            })

    # --- GERAÇÃO DO DATAFRAME FINAL ---
    df_objetivas = pd.DataFrame(dados_exportacao)

    # Cria aba de discursivas vazia (necessário para importar sem erro)
    colunas_disc = [
        "COD_ULTIMO_NIVEL_CONTEUDO", "NOME_ULTIMO_NIVEL_CONTEUDO", "COD_QUESTAO",
        "TIPO_QUESTAO", "NIVEL_QUESTAO", "JUSTIFICATIVA", "ENUNCIADO",
        "TIPO_RESPOSTA", "TAMANHO_RESPOSTA", "IMPRIMIR_PAUTA", "CAMPOS_CUSTOMIZADOS"
    ]
    df_discursivas = pd.DataFrame(columns=colunas_disc)

    print(f"💾 Salvando arquivo '{ARQUIVO_SAIDA}'...")
    
    try:
        with pd.ExcelWriter(ARQUIVO_SAIDA, engine='openpyxl') as writer:
            df_objetivas.to_excel(writer, sheet_name='questoes_objetivas', index=False)
            df_discursivas.to_excel(writer, sheet_name='questoes_discursivas', index=False)
        print(f"✅ Sucesso! Arquivo gerado: {os.path.abspath(ARQUIVO_SAIDA)}")
        
    except Exception as e:
        print(f"❌ Erro ao salvar: {e}")
        print("Dica: Verifique se o arquivo Excel não está aberto em outro programa.")

if __name__ == "__main__":
    main()