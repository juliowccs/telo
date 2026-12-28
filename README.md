# Monitor de Promoções no Telegram -> ntfy.sh

Monitora mensagens em tempo real nos seus chats e canais do Telegram em busca de promoções de monitores e envia notificações push urgentes para o seu celular via **ntfy.sh**.

## 1. Obter `API_ID` e `API_HASH` no Telegram
1. Acesse [my.telegram.org](https://my.telegram.org) e faça login com seu número de telefone.
2. Vá em **API development tools** e crie um novo app (pode colocar qualquer nome e plataforma).
3. Copie o **App api_id** e o **App api_hash**.

## 2. Configurar o app ntfy no celular
1. Instale o app **ntfy** (Android/iOS).
2. Toque em **+** para se inscrever em um tópico.
3. Escolha um nome único e difícil de adivinhar (ex: `promo-monitores-joao-9821`).
4. Use esse mesmo nome no `NTFY_TOPIC` do seu `.env`.

## 3. Configurar e rodar o projeto
```bash
# 1. Crie e ative um ambiente virtual (opcional, recomendado)
python -m venv .venv
.venv\Scripts\activate  # Windows

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Crie o arquivo .env a partir do exemplo e preencha seus dados
copy .env.example .env

# 4. (Opcional) Teste se o Telegram e o ntfy estão funcionando
python monitor.py --test

# 5. Execute o app completo com interface gráfica + System Tray
pythonw app.py

# Ou rode apenas no terminal (sem interface)
python monitor.py

# Ou rode apenas no System Tray (sem janela principal)
pythonw tray.py
```

No modo **App Completo (`app.py`)**, fechar a janela minimiza o programa para o System Tray. O histórico de promoções e preços fica salvo localmente em `promos.db` (SQLite) e os logs em `monitor.log`.
Certifique-se de ter feito o login inicial pelo terminal (`python monitor.py --test`) antes de abrir o `app.py` ou `tray.py`.

Na primeira execução, o Telethon vai pedir seu número de telefone e o código de verificação enviado pelo próprio Telegram. Depois disso, a sessão fica salva no arquivo `monitor_session.session`.
