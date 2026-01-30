import os
import sys
import time

# Tenta importar os módulos dos robôs.
# Se algum der erro, avisa qual está faltando.
try:
    print("🔄 Carregando módulos dos robôs...")
    import robo_ENEM
    import gestor_enem    # O Gestor chama o Limpador internamente
    import leitor_enem
    import exportador_enem
    print("✅ Módulos carregados com sucesso!\n")
except ImportError as e:
    print(f"\n❌ ERRO CRÍTICO: Não foi possível importar um dos robôs.")
    print(f"Detalhe do erro: {e}")
    print("Certifique-se de que todos os arquivos (.py) estão na mesma pasta.")
    input("Pressione ENTER para sair...")
    sys.exit()

def separador(titulo):
    print(f" {titulo.center(58)} ")

def main():
    separador("🤖 FÁBRICA DE QUESTÕES ENEM - FLUXO COMPLETO")
    
    # --- ETAPA 1: DOWNLOAD ---
    # O robô de download é opcional, pois você pode já ter os arquivos.
    separador("PASSO 1: DOWNLOAD")
    print("Você deseja baixar novas provas do site do INEP?")
    resp = input(">>> Digite [s] para Sim ou [n] para Não: ").strip().lower()
    
    if resp == 's':
        try:
            robo_ENEM.main()
        except Exception as e:
            print(f"⚠️ Erro no Download: {e}")
            print("Tentando prosseguir para a próxima etapa...")
    else:
        print("⏩ Pulando etapa de download.")

    # --- ETAPA 2: LIMPEZA E ORGANIZAÇÃO ---
    # O Gestor verifica a pasta de downloads e aciona o Limpador
    separador("PASSO 2: GESTÃO E LIMPEZA")
    
    if os.path.exists("Downloads_ENEM"):
        print("Iniciando Gestor para organizar e limpar os PDFs...")
        try:
            # O gestor_enem possui um menu interativo. 
            # Ele vai te perguntar qual ano processar.
            gestor_enem.main()
        except Exception as e:
            print(f"❌ Erro na Gestão: {e}")
    else:
        print("⚠️ Pasta 'Downloads_ENEM' não encontrada. Nada para organizar.")

    # --- ETAPA 3: EXTRAÇÃO PARA BANCO DE DADOS ---
    # O Leitor varre a pasta limpa e alimenta o SQL
    separador("PASSO 3: EXTRAÇÃO E GABARITO (OCR -> SQL)")
    
    if os.path.exists("ENEM_Limpo"):
        print("Lendo arquivos limpos e alimentando o banco de dados...")
        try:
            leitor_enem.main()
        except Exception as e:
            print(f"❌ Erro na Leitura: {e}")
    else:
        print("⚠️ Pasta 'ENEM_Limpo' não encontrada. Execute o Passo 2 primeiro.")

    # --- ETAPA 4: EXPORTAÇÃO PARA EXCEL ---
    # O Exportador pega do SQL e cria o arquivo Prova Fácil
    separador("PASSO 4: EXPORTAÇÃO FINAL (SQL -> EXCEL)")
    
    if os.path.exists("banco_enem.db"):
        print("Gerando planilha formatada...")
        try:
            exportador_enem.main()
        except Exception as e:
            print(f"❌ Erro na Exportação: {e}")
    else:
        print("⚠️ Banco de dados 'banco_enem.db' não encontrado. Execute o Passo 3 primeiro.")

    # --- CONCLUSÃO ---
    separador("🏁 PROCESSO FINALIZADO 🏁")
    
    caminho_excel = os.path.abspath("Importacao_ProvaFacil.xlsx")
    if os.path.exists(caminho_excel):
        print(f"✅ SUCESSO! Arquivo gerado em:")
        print(f"   📂 {caminho_excel}")
    else:
        print("⚠️ O fluxo terminou, mas o arquivo Excel não foi encontrado.")

    input("\nPRESSIONE ENTER PARA SAIR...")

if __name__ == "__main__":
    main()