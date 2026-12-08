BIANCA ALVES BEAUTY — projeto revisado

O que mudou nesta versão:
- Imagens otimizadas: WebP, 1000 px de largura, nomes curtos (b1, u1..u8, m1..m8).
  static/img caiu de ~13 MB para ~1,2 MB. Pastas duplicadas (unhas/, maquiagens/, bianca/) e venv/ removidas.
- Tela inicial com duas opções: "Agendar pelo site" e "Agendar pelo WhatsApp" (também no banner final e em Contato).
- Agendamento sem e-mail: nome completo, telefone, serviço, data, hora e observação adicional.
  Bancos antigos são migrados automaticamente (a coluna e-mail é removida, os agendamentos são mantidos).
- Imagens sem corte no PC (caixas seguem a proporção da foto).
- Correções de CSS no celular (ver static/css/style.css, bloco "Correções v2").

Estrutura:
- app.py: servidor Flask e API de horários/agendamento.
- templates/: páginas do site.
- static/css/style.css, static/js/: estilos e scripts.
- static/img/: imagens.

Configuração (variáveis opcionais): DB_PATH, TZ, ADMIN_TOKEN, WHATSAPP_NUMBER
- WHATSAPP_NUMBER: DDI+DDD+número, só dígitos (padrão: 5531984980880).
- Horário: segunda a sábado, 09:00–18:00 (último início às 17:00).

Rodar: pip install -r requirements.txt && DB_PATH=./agenda.db python app.py
Docker: docker compose up --build
