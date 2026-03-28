import os
import time
import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# --- НАСТРОЙКИ ---
import os

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

CHAT_ID = '559345163'
SCOPES = ['https://www.googleapis.com/auth/business.manage']

def get_creds():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return creds

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": text})

def start_bot():
    creds = get_creds()
    headers = {'Authorization': f'Bearer {creds.token}'}
    
    print("✅ Авторизация успешна!")

    # Пытаемся найти аккаунты через разные ветки API
    print("🔎 Ищу ваши бизнес-аккаунты...")
    
    # Сначала пробуем Account Management API
    acc_url = 'https://mybusinessaccountmanagement.googleapis.com/v1/accounts'
    acc_req = requests.get(acc_url, headers=headers)
    data = acc_req.json()
    
    accounts = data.get('accounts', [])
    
    # Если пусто, пробуем старый метод (иногда срабатывает)
    if not accounts:
        acc_req = requests.get('https://mybusinessbusinessinformation.googleapis.com/v1/accounts', headers=headers)
        accounts = acc_req.json().get('accounts', [])

    if not accounts:
        print("❌ ОШИБКА: Google не видит ни одного бизнеса на этой почте.")
        print("Ответ от Google:", data)
        return

    # Перебираем все аккаунты, чтобы найти Body Beauty
    for acc in accounts:
        acc_name = acc['name']
        print(f"📡 Проверяю аккаунт: {acc.get('accountName', acc_name)}")
        
        # Ищем локации внутри этого аккаунта
        loc_url = f'https://mybusinessbusinessinformation.googleapis.com/v1/{acc_name}/locations?readMask=name,title'
        loc_req = requests.get(loc_url, headers=headers)
        locations = loc_req.json().get('locations', [])
        
        if locations:
            # Нашли! Берем первую (Body Beauty)
            loc_name = locations[0]['name']
            loc_title = locations[0]['title']
            print(f"✅ НАЙДЕНО: {loc_title}")
            send_telegram(f"🚀 Робот Body Beauty запущен для: {loc_title}")
            
            # Запускаем бесконечный цикл мониторинга
            monitor_reviews(headers, loc_name, creds)
            return

    print("❌ Аккаунты найдены, но внутри них нет локаций (студий).")

def monitor_reviews(headers, loc_name, creds):
    last_review_id = None
    while True:
        try:
            if creds.expired:
                creds.refresh(Request())
                headers['Authorization'] = f'Bearer {creds.token}'

            rev_url = f"https://mybusinessreviews.googleapis.com/v1/{loc_name}/reviews"
            rev_req = requests.get(rev_url, headers=headers)
            reviews = rev_req.json().get('reviews', [])

            if reviews:
                latest = reviews[0]
                current_id = latest['reviewId']
                if current_id != last_review_id:
                    if last_review_id is not None:
                        name = latest['reviewer']['displayName']
                        stars = latest['starRating']
                        comment = latest.get('comment', '(без текста)')
                        msg = f"🌟 Новый отзыв Body Beauty!\n👤 {name}\n⭐ Рейтинг: {stars}/5\n💬 {comment}"
                        send_telegram(msg)
                    last_review_id = current_id
            
            print(f"⏳ {time.strftime('%H:%M:%S')} - Проверка... Ок")
            time.sleep(600)
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            time.sleep(60)

if __name__ == "__main__":
    start_bot()