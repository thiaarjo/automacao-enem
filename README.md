#  Gerador de Questões ENEM com IA (Python + n8n)

>Desenvolvido por Thiago Azevedo de Araujo, estudante de Ciências da Computação, para fins estudantis

> Uma ferramenta de automação que utiliza Inteligência Artificial para criar questões inéditas no estilo do ENEM e exportá-las formatadas para a plataforma **Prova Fácil**.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![n8n](https://img.shields.io/badge/n8n-Workflow-orange)
![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini-green)
![SQLite](https://img.shields.io/badge/Database-SQLite-lightgrey)

##  Sobre o Projeto

Este projeto resolve o problema da criação manual de simulados. Ele combina um script Python local com um fluxo de trabalho no n8n para:

1.  **Ler exemplos reais** de um banco de dados SQLite (`banco_enem.db`) para aprender o "estilo" de escrita da matéria.
2.  **Solicitar à IA** (Google Gemini via n8n) a criação de questões inéditas sobre um tema específico (ex: "Logaritmo", "Vargas").
3.  **Garantir a quantidade exata** usando uma estratégia de *loop* requisição-por-requisição (evitando cortes por limite de tokens).
4.  **Exportar automaticamente** para Excel (`.xlsx`) com abas separadas, seguindo rigorosamente o layout de importação da plataforma **Prova Fácil**.

##  Arquitetura

O fluxo de dados funciona da seguinte maneira:

`Python (Input do Usuário)` ➔ `SQLite (Busca de Exemplos)` ➔ `Webhook (n8n)` ➔ `Google Gemini (Geração)` ➔ `Python (Validação e Loop)` ➔ `Excel (Exportação Final)`

## 🛠️ Tecnologias Utilizadas

* **Python:** Controle lógico, conexão com banco e manipulação de arquivos.
    * *Bibliotecas:* `requests`, `pandas`, `sqlite3`, `openpyxl`.
* **n8n:** Orquestração da IA e tratamento de Prompt (Low-Code).
* **Google Gemini 1.5 Flash:** Modelo de linguagem (LLM) responsável pela criatividade.
* **SQLite:** Armazenamento local de questões antigas para referência de estilo.

##  Pré-requisitos

* Python 3.x instalado.
* n8n instalado (localmente ou em servidor) e rodando.
* Uma API Key do Google AI Studio (Gemini).
* Arquivo `banco_enem.db` na raiz do projeto (contendo questões antigas).

##  Instalação e Configuração

1.  **Clone o repositório:**
    ```bash
    git clone [https://github.com/SEU_USUARIO/gerador-questoes-enem.git](https://github.com/SEU_USUARIO/gerador-questoes-enem.git)
    cd gerador-questoes-enem
    ```

2.  **Instale as dependências do Python:**
    ```bash
    pip install pandas requests openpyxl
    ```

3.  **Configure o n8n:**
    * Importe o arquivo `workflow_n8n.json` (disponível neste repositório) para o seu n8n.
    * Configure sua credencial do Google Gemini no nó de IA.
    * Ative o workflow e copie a URL de Produção.

4.  **Configure o Script:**
    * Abra o arquivo `ponte_n8n.py`.
    * Atualize a variável `WEBHOOK_URL_N8N` com a URL do seu n8n.

##  Como Usar

Execute o script principal:

```powershell
python ponte_n8n.py
