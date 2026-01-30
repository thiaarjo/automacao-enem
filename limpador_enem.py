import os
import fitz  # PyMuPDF
import shutil

def garantir_pasta(caminho):
    """Cria a pasta se ela não existir."""
    if not os.path.exists(caminho):
        os.makedirs(caminho)

def executar_limpeza(caminho_entrada, caminho_saida):
    """
    Lê o arquivo original, limpa (se for prova) e salva no caminho de saída.
    O caminho de saída já deve incluir a estrutura de pastas correta (Ano/Tipo).
    """
    try:
        # Garante que a pasta do Ano/Tipo existe antes de salvar
        pasta_destino = os.path.dirname(caminho_saida)
        garantir_pasta(pasta_destino)

        # CASO 1: GABARITO (Só copia)
        if "GABARITO" in caminho_entrada.upper():
            shutil.copy2(caminho_entrada, caminho_saida)
            return True, "Copiado (Gabarito)"

        # CASO 2: PROVA (Limpeza Cirúrgica)
        doc = fitz.open(caminho_entrada)
        total_paginas = len(doc)
        paginas_para_remover = set()
        
        # 1. Remove Capa (0) e Contracapa (Última)
        paginas_para_remover.add(0)
        if total_paginas > 1:
            paginas_para_remover.add(total_paginas - 1)

        # 2. Caça Redação (Texto e Rascunho)
        # Varre apenas o miolo da prova
        for i in range(1, total_paginas - 1):
            texto = doc[i].get_text().upper()
            if "PROPOSTA DE REDAÇÃO" in texto or "RASCUNHO DA REDAÇÃO" in texto:
                paginas_para_remover.add(i)

        # 3. Gera PDF Limpo
        doc_novo = fitz.open()
        paginas_mantidas = 0
        
        for i in range(total_paginas):
            if i not in paginas_para_remover:
                doc_novo.insert_pdf(doc, from_page=i, to_page=i)
                paginas_mantidas += 1
        
        if paginas_mantidas > 0:
            doc_novo.save(caminho_saida)
            removidas = total_paginas - paginas_mantidas
            msg = f"Limpo (-{removidas} págs)"
            retorno = True
        else:
            msg = "Arquivo vazio (erro)"
            retorno = False
            
        doc.close()
        doc_novo.close()
        return retorno, msg

    except Exception as e:
        return False, f"Erro: {str(e)}"