import os
import re
from collections import defaultdict
import limpador_enem  # Chama o operário

# --- CONFIGURAÇÃO ---
PASTA_DOWNLOADS = "Downloads_ENEM"
PASTA_LIMPA = "ENEM_Limpo"

def analisar_nome_arquivo(nome_arquivo):
    # Padrão: ENEM_2019_D1_AZUL_PROVA.pdf
    padrao = r"ENEM_(\d{4})_(D\d)_([A-Z]+)_([A-Z]+)\.pdf"
    match = re.search(padrao, nome_arquivo, re.IGNORECASE)
    if match:
        return match.group(1), match.group(2), match.group(3), match.group(4)
    return None, None, None, None

def mapear_arquivos():
    inventario = defaultdict(list)
    
    if not os.path.exists(PASTA_DOWNLOADS):
        print(f"❌ Pasta '{PASTA_DOWNLOADS}' não encontrada.")
        return None

    print("📂 Mapeando arquivos baixados...")
    for root, dirs, files in os.walk(PASTA_DOWNLOADS):
        for arquivo in files:
            if not arquivo.endswith(".pdf"): continue
            
            ano, dia, cor, tipo = analisar_nome_arquivo(arquivo)
            if ano:
                caminho_completo = os.path.join(root, arquivo)
                # Adiciona o 'ano' no dicionário para usarmos na pasta de destino
                inventario[ano].append({
                    "ano": ano,
                    "arquivo": arquivo,
                    "caminho": caminho_completo,
                    "dia": dia,
                    "tipo": tipo
                })
    return inventario

def main():
    print("\n🕵️‍♂️ GESTOR ENEM: Painel de Controle\n")
    
    dados = mapear_arquivos()
    if not dados: return

    # --- MENU VISUAL ---
    anos_disponiveis = sorted(dados.keys(), reverse=True)
    
    print("-" * 50)
    print("📦 PACOTES DISPONÍVEIS:")
    opcoes = {}
    
    for i, ano in enumerate(anos_disponiveis, 1):
        qtd_provas = len([x for x in dados[ano] if "PROVA" in x['tipo']])
        qtd_gabs = len([x for x in dados[ano] if "GABARITO" in x['tipo']])
        
        print(f" [{i}] ENEM {ano} ➔ {qtd_provas} Provas | {qtd_gabs} Gabaritos")
        opcoes[str(i)] = ano

    print("-" * 50)
    print("DIGITE:")
    print(" -> O número do ano (ex: 1)")
    print(" -> 'T' para limpar TODOS os anos")
    
    escolha = input("\n>>> Opção: ").strip().upper()
    
    fila_de_trabalho = []
    
    if escolha == 'T':
        for ano in anos_disponiveis:
            fila_de_trabalho.extend(dados[ano])
    elif escolha in opcoes:
        fila_de_trabalho.extend(dados[opcoes[escolha]])
    else:
        print("❌ Opção inválida.")
        return

    # --- EXECUÇÃO DO TRABALHO ---
    if fila_de_trabalho:
        print(f"\n🚀 Processando {len(fila_de_trabalho)} arquivos...")
        
        sucessos = 0
        for item in fila_de_trabalho:
            # DEFINIÇÃO DA ESTRUTURA DE PASTAS:
            # ENEM_Limpo / {ANO} / {PROVAS ou GABARITOS} / arquivo.pdf
            
            pasta_tipo = "PROVAS" if "PROVA" in item['tipo'] else "GABARITOS"
            
            caminho_saida = os.path.join(
                PASTA_LIMPA, 
                item['ano'],      # Pasta do Ano (ex: 2019)
                pasta_tipo,       # Pasta do Tipo (ex: PROVAS)
                item['arquivo']
            )
            
            # Manda o Limpador trabalhar
            ok, msg = limpador_enem.executar_limpeza(item['caminho'], caminho_saida)
            
            status = "✅" if ok else "❌"
            print(f"{status} [{item['ano']}] {item['arquivo']} -> {msg}")
            
            if ok: sucessos += 1

        print(f"✨ Concluído! {sucessos} arquivos organizados em '{PASTA_LIMPA}'.")

if __name__ == "__main__":
    main()