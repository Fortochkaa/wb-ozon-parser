from math import prod
import telebot
import sqlite3
from telebot import types
import requests
import schedule
import time
from threading import Thread
import json
import logging
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.microsoft import EdgeChromiumDriverManager
import random
import pickle  
from selenium.webdriver.common.keys import Keys  
from selenium.webdriver.common.action_chains import ActionChains  
from selenium.common.exceptions import NoSuchElementException, TimeoutException  
import os
os.environ['WDM_SSL_VERIFY'] = '0'



from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from webdriver_manager.microsoft import EdgeChromiumDriverManager


service = Service(executable_path=r"C:\driver\msedgedriver.exe")
driver = webdriver.Edge(service=service)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


bot = telebot.TeleBot("7835133323:AAFppcjjQjbqMW_G8TF8elVAbroKl_dYaKU")

# Настройки прокси для Ozon
OZON_PROXY = "http://62.205.169.74:53281" 

def get_db_connection():
    return sqlite3.connect('data.db')

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS articles (
        user_id INTEGER,
        article TEXT,
        platform TEXT,
        time_rate INTEGER DEFAULT 3600,
        waiting_price REAL,
        current_price REAL,
        last_check INTEGER,
        product_name TEXT,
        image_url TEXT,
        PRIMARY KEY (user_id, article, platform))
    ''')
    conn.commit()
    conn.close()

init_db()

user_states = {}

# Парсинг данных с Wildberries
def parse_wildberries(article):
    url = f"https://u-card.wb.ru/cards/v4/detail?appType=1&curr=rub&dest=-1255987&spp=30&hide_dtype=11&ab_testing=false&ab_testing=false&lang=ru&nm={article}"
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
            "Accept": "application/json"
        }
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        products = data.get("products", [])

        if products:
            product = products[0]
            print (products)
            # Получаем цену из sizes[0].price.product (в копейках)
            price_kopecks = product.get("sizes", [{}])[0].get("price", {}).get("product", 0)
            price = price_kopecks / 100  # Конвертируем в рубли
            print(article)
            name = product.get("name", "Неизвестное название")
            print (name)

            # Формируем URL изображения используя root
   
            root = product.get("root")
            
            print(root)
            print("    ")
            if root:
                root_str = str(root).zfill(8)
                print(root_str)
                print("    ")
                vol = root_str[:4]
                print(vol)
                print("    ")
                part = root_str[:6]
                print(part)
                print("    ")
                image_url = f"https://nsk-basket-cdn-09.geobasket.ru/vol{int(article)//100000}/part{int(article)//1000}/{article}/images/big/1.webp"
                
             
                print(image_url)
                print("    ")
            else:
                image_url = f"https://images.wbstatic.net/big/new/{article}-1.webp"
            
            return {
                'price': price,
                'name': name,
                'image_url': image_url
            }
        return None
    except Exception as e:
        logger.error(f"Ошибка при парсинге WB артикула {article}: {e}")
        return None


from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.microsoft import EdgeChromiumDriverManager
import random


import requests
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
import re

def create_session():
    """Создание сессии с повторными попытками"""
    session = requests.Session()
    
    # Настройка повторных попыток
    retry_strategy = Retry(
        total=3,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    return session

def parse_ozon_requests(sku):
    session = create_session()
    try:
        logger.info(f"Парсим Ozon через requests: {sku}")
        
        # Улучшенные заголовки
        headers = {
            'authority': 'www.ozon.ru',
            'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'accept-language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            'cache-control': 'no-cache',
            'dnt': '1',
            'pragma': 'no-cache',
            'sec-ch-ua': '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'document',
            'sec-fetch-mode': 'navigate',
            'sec-fetch-site': 'none',
            'sec-fetch-user': '?1',
            'upgrade-insecure-requests': '1',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
        }
        
        # Добавляем cookies для имитации реального пользователя
        cookies = {
            '__Secure-auth-id': '1',
            'device_id': '1',
            'ozon_uid': '1',
        }
        
        urls_to_try = [
            f"https://www.ozon.ru/product/{sku}/",
            f"https://ozon.ru/product/{sku}/",
            f"https://www.ozon.ru/api/composer-api.bx/page/json/v2?url=/product/{sku}/",
            f"https://mobile.ozon.ru/product/{sku}/",
            f"https://api.ozon.ru/composer-api.bx/page/json/v2?url=/product/{sku}/"
        ]
        
        for url in urls_to_try:
            try:
                logger.info(f"Пробуем URL: {url}")
                
                response = session.get(
                    url,
                    headers=headers,
                    cookies=cookies,
                    timeout=15,
                    verify=True,  # Включаем проверку SSL
                    allow_redirects=True
                )
                
                logger.info(f"Статус код: {response.status_code}")
                
                if response.status_code == 200:
                    content = response.text
                    
                    # Ищем данные разными способами
                    data = extract_ozon_data(content, sku)
                    if data:
                        logger.info(f"Успешно спарсили через requests: {data['name']}, цена: {data['price']}₽")
                        return data
                    
                    # Дополнительные попытки извлечения данных
                    data = extract_ozon_data_alternative(content, sku)
                    if data:
                        logger.info(f"Успешно спарсили (альтернативный метод): {data['name']}, цена: {data['price']}₽")
                        return data
                
                time.sleep(random.uniform(2, 4))
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"Ошибка при запросе к {url}: {str(e)}")
                continue
            except Exception as e:
                logger.warning(f"Неожиданная ошибка при запросе к {url}: {str(e)}")
                continue
        
        logger.error("Не удалось получить данные через requests")
        return None
        
    except Exception as e:
        logger.error(f"Ошибка при парсинге через requests: {str(e)}")
        return None

def extract_ozon_data(content, sku):
    """Основной метод извлечения данных из контента Ozon"""
    try:
        # Способ 1: Ищем JSON-LD данные (самый надежный способ)
        json_ld_pattern = r'<script[^>]*type="application/ld\+json"[^>]*>\s*({.*?})\s*</script>'
        match = re.search(json_ld_pattern, content, re.DOTALL | re.IGNORECASE)
        
        if match:
            try:
                json_ld = json.loads(match.group(1))
                
                # Проверяем, что это товар и SKU совпадает
                if (json_ld.get('@type') == 'Product' and 
                    str(json_ld.get('sku')) == str(sku)):
                    
                    # Извлекаем основные данные
                    name = json_ld.get('name', 'Неизвестное название')
                    
                    # Извлекаем цену
                    price = None
                    offers = json_ld.get('offers', {})
                    if offers:
                        price_str = offers.get('price', '')
                        if price_str:
                            try:
                                price = float(str(price_str).replace(' ', ''))
                            except (ValueError, TypeError):
                                price = None
                    
                    # Извлекаем изображение
                    image_url = json_ld.get('image', '')
                    
                    # Извлекаем дополнительную информацию
                    brand = json_ld.get('brand', '')
                    rating_info = json_ld.get('aggregateRating', {})
                    rating = rating_info.get('ratingValue', '')
                    review_count = rating_info.get('reviewCount', '')
                    
                    logger.info(f"Найдены данные в JSON-LD: {name}, цена: {price}₽, бренд: {brand}, рейтинг: {rating}")
                    
                    if name and name != 'Неизвестное название':
                        return {
                            'price': price,
                            'name': name,
                            'image_url': image_url,
                            'brand': brand,
                            'rating': rating,
                            'review_count': review_count
                        }
            except json.JSONDecodeError as e:
                logger.warning(f"Ошибка декодирования JSON-LD: {str(e)}")
        
        # Способ 2: Ищем в мета-тегах Open Graph (резервный способ)
        data_from_meta = extract_from_meta_tags(content)
        if data_from_meta:
            logger.info(f"Найдены данные в мета-тегах: {data_from_meta['name']}")
            return data_from_meta
        
        # Способ 3: Ищем __APP_DATA__ (старый способ, на всякий случай)
        app_data_patterns = [
            r'window\.__APP_DATA__\s*=\s*({.*?})\s*;?\s*</script>',
            r'<script[^>]*id="__APP_DATA__"[^>]*>({.*?})</script>',
        ]
        
        for pattern in app_data_patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                try:
                    json_data = json.loads(match.group(1))
                    product_info = json_data.get('productCard', {}).get('product', {})
                    
                    data = parse_product_info(product_info)
                    if data:
                        logger.info(f"Найдены данные в __APP_DATA__: {data['name']}")
                        return data
                except json.JSONDecodeError:
                    continue
        
        logger.warning("Не удалось извлечь данные ни одним из методов")
        return None
        
    except Exception as e:
        logger.warning(f"Ошибка при извлечении данных: {str(e)}")
        return None

def extract_from_meta_tags(content):
    """Извлечение данных из мета-тегов"""
    try:
        # Извлекаем название из Open Graph
        name_pattern = r'<meta[^>]*property="og:title"[^>]*content="([^"]*)"'
        name_match = re.search(name_pattern, content, re.IGNORECASE)
        
        # Извлекаем описание
        desc_pattern = r'<meta[^>]*name="description"[^>]*content="([^"]*)"'
        desc_match = re.search(desc_pattern, content, re.IGNORECASE)
        
        # Извлекаем изображение
        image_pattern = r'<meta[^>]*property="og:image"[^>]*content="([^"]*)"'
        image_match = re.search(image_pattern, content, re.IGNORECASE)
        
        name = None
        if name_match:
            name = name_match.group(1)
            # Убираем лишнюю информацию из названия (артикул и т.д.)
            if 'купить на OZON' in name:
                name = name.split('купить на OZON')[0].strip()
            elif '(' in name and ')' in name:
                # Убираем артикул в скобках
                name = re.sub(r'\s*\(\d+\)\s*$', '', name)
        
        # Если не нашли в og:title, пробуем из description
        if not name and desc_match:
            desc = desc_match.group(1)
            # Извлекаем название из описания (первая часть до тире)
            if ' – ' in desc:
                name = desc.split(' – ')[0].strip()
            elif '(' in desc and ')' in desc:
                # Убираем артикул в скобках
                name = re.sub(r'\s*\(\d+\)\s*$', '', desc.split(' – ')[0] if ' – ' in desc else desc)
        
        image_url = image_match.group(1) if image_match else None
        
        if name:
            return {
                'price': None,  # Из мета-тегов цену не извлечь
                'name': name,
                'image_url': image_url
            }
        
        return None
        
    except Exception as e:
        logger.warning(f"Ошибка при извлечении из мета-тегов: {str(e)}")
        return None

def parse_product_info(product_info):
    """Парсинг информации о товаре из productInfo (старый формат)"""
    try:
        price_str = product_info.get('price', {}).get('price', '').replace(' ', '')
        price = float(price_str) if price_str and price_str.replace('.', '').isdigit() else None
        
        name = product_info.get('title', 'Неизвестное название')
        
        images = product_info.get('images', [])
        image_url = images[0] if images else None
        
        if name and name != 'Неизвестное название':
            return {
                'price': price,
                'name': name,
                'image_url': image_url
            }
        
        return None
    except Exception as e:
        logger.warning(f"Ошибка парсинга product_info: {str(e)}")
        return None

def extract_ozon_data_alternative(content, sku):
    """Альтернативные методы извлечения данных"""
    try:
        # Ищем в meta-тегах
        meta_patterns = {
            'name': r'<meta[^>]*property="og:title"[^>]*content="([^"]*)"',
            'price': r'<meta[^>]*property="product:price:amount"[^>]*content="([^"]*)"',
            'image': r'<meta[^>]*property="og:image"[^>]*content="([^"]*)"'
        }
        
        extracted_data = {}
        for key, pattern in meta_patterns.items():
            match = re.search(pattern, content)
            if match:
                extracted_data[key] = match.group(1)
        
        if extracted_data.get('name'):
            price = None
            if extracted_data.get('price'):
                try:
                    price = float(extracted_data['price'])
                except ValueError:
                    pass
            
            return {
                'price': price,
                'name': extracted_data['name'],
                'image_url': extracted_data.get('image')
            }
        
        # Ищем в заголовке h1
        h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', content, re.DOTALL)
        if h1_match:
            name = re.sub(r'<[^>]+>', '', h1_match.group(1)).strip()
            if name and len(name) > 5:  # Проверяем, что название адекватное
                return {
                    'price': None,
                    'name': name,
                    'image_url': None
                }
        
        return None
        
    except Exception as e:
        logger.warning(f"Ошибка при альтернативном извлечении данных: {str(e)}")
        return None

def parse_product_info(product_info):
    """Парсинг информации о товаре из JSON"""
    try:
        price_str = product_info.get('price', {}).get('price', '').replace(' ', '')
        price = float(price_str) if price_str and price_str.replace('.', '').isdigit() else None
        
        name = product_info.get('title', 'Неизвестное название')
        
        images = product_info.get('images', [])
        image_url = images[0] if images else None
        
        if name and name != 'Неизвестное название':
            return {
                'price': price,
                'name': name,
                'image_url': image_url
            }
        
        return None
    except Exception as e:
        logger.warning(f"Ошибка парсинга product_info: {str(e)}")
        return None
def parse_ozon_selenium(sku):
    driver = None
    try:
        logger.info(f"Парсим Ozon через Selenium: {sku}")
        
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
        
        # Настройка Chrome
        chrome_options = Options()
        
        # Минимальные настройки для обхода блокировок
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # User-Agent desktop браузера
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        chrome_options.add_argument(f"--user-agent={user_agent}")
        
        # Инициализация Chrome
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=chrome_options
        )
        
        # Скрытие автоматизации
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(10)
        
        # Задержка перед запросом
        time.sleep(random.uniform(3, 6))
        
        url = f"https://www.ozon.ru/product/{sku}/"
        logger.info(f"Загружаем страницу: {url}")
        
        driver.get(url)
        
        # Ждем загрузки и проверяем контент
        time.sleep(20)
        
      
         
        # Сохраняем HTML для анализа
        page_source = driver.page_source

        print("////////////////////////////////////////////////////")
        print(page_source)
        print("/////////////////////a////////")
        print("////////////////////////////////////////////////////")

        
        print("////////////////////////////////////////////////////")
        print("///////////////dddddd//////////////////////")
        print("////////////////////////////////////////////////////")

        # Пробуем извлечь данные из HTML
        data = extract_ozon_data(page_source, sku)
        print(data)
        print("////////////////////////////////////////////////////")
        print("//////////ffffffff//////")
        print("////////////////////////////////////////////////////")

        if data:
            logger.info(f"Успешно спарсили через Selenium: {data['name']}, цена: {data['price']}₽")
            return data
        
        # Если не нашли в HTML, пробуем через JavaScript
        try:
            script_data = driver.execute_script("""
                if (window.__APP_DATA__) {
                    return window.__APP_DATA__;
                }
                return null;
            """)
            
            if script_data:
                product_info = script_data.get('productCard', {}).get('product', {})
                data = parse_product_info(product_info)
                if data:
                    logger.info(f"Успешно спарсили через JS: {data['name']}, цена: {data['price']}₽")
                    return data
        except Exception as e:
            logger.warning(f"Ошибка при выполнении JS: {str(e)}")
        
        logger.error("Не удалось извлечь данные через Selenium")
        return None
        
    except Exception as e:
        logger.error(f"Ошибка при парсинге через Selenium: {str(e)}")
        return None
    finally:
        if driver:
            try:
                driver.quit()
                logger.info("Драйвер Chrome закрыт")
            except Exception as e:
                logger.error(f"Ошибка при закрытии драйвера: {str(e)}")
def parse_ozon_combined(sku):
    """Комбинированный подход: сначала requests, потом Selenium"""
    logger.info("Метод requests не сработал, пробуем Selenium...")
    data = parse_ozon_selenium(sku)
    if data:
        return data
    
    logger.error("Все методы парсинга Ozon не сработали")
    return None

# Функция проверки цен
def check_prices():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT user_id, article, platform, waiting_price FROM articles")
    items = cursor.fetchall()
    
    for user_id, article, platform, waiting_price in items:
        if platform == 'wb':
            data = parse_wildberries(article)
        elif platform == 'oz':
            data = parse_ozon_combined(article)
        else:
            continue
            
        if not data or data.get('price') is None:
            logger.warning(f"Не удалось получить данные для {platform} артикула {article}")
            continue
            
        current_price = data['price']
        name = data.get('name', 'Неизвестное название')
        image_url = data.get('image_url')
        
        # Обновляем данные в базе
        cursor.execute('''
            UPDATE articles 
            SET current_price = ?, 
                product_name = ?, 
                image_url = ?,
                last_check = strftime('%s','now')
            WHERE user_id = ? AND article = ? AND platform = ?
        ''', (current_price, name, image_url, user_id, article, platform))
        conn.commit()
        
        # Проверяем условие цены
        if current_price <= waiting_price:
            message = (f"🚨 Цена на товар достигла цели!\n\n"
                       f"🏷️ *{name}*\n"
                       f"🔢 Артикул: `{article}` ({'WB' if platform == 'wb' else 'Ozon'})\n"
                       f"💰 Текущая цена: *{current_price}₽*\n"
                       f"🎯 Ваша цена: *{waiting_price}₽*")
            
            try:
                if image_url:
                    bot.send_photo(user_id, image_url, caption=message, parse_mode='Markdown')
                else:
                    bot.send_message(user_id, message, parse_mode='Markdown')
            except Exception as e:
                logger.error(f"Ошибка отправки сообщения: {str(e)}")
    
    conn.close()

# Запуск планировщика
def run_scheduler():
    schedule.every(30).minutes.do(check_prices)
    while True:
        schedule.run_pending()
        time.sleep(1)

scheduler_thread = Thread(target=run_scheduler)
scheduler_thread.daemon = True
scheduler_thread.start()

# Обработчики бота
@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=1)
    button1 = types.InlineKeyboardButton("Информация", callback_data='info')
    button2 = types.InlineKeyboardButton("Добавить новый артикул", callback_data='new_article')
    button3 = types.InlineKeyboardButton("Мои артикулы", callback_data='my_articles')
    button4 = types.InlineKeyboardButton("Установить интервал проверки", callback_data='set_interval')
    markup.add(button1, button2, button3, button4)
    bot.send_message(message.chat.id, "Здравствуйте! Выберите действие:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: True)
def callback_inline(call):
    user_id = call.from_user.id
    
    if call.data == "info":
        bot.send_message(call.message.chat.id, 
                        "Привет! Я бот, который поможет тебе отслеживать цены товаров на Wildberries и Ozon.\n\n"
                        "Просто добавь артикул товара и установи желаемую цену. "
                        "Я буду проверять цену и сообщу, когда она упадёт ниже твоей цели.")
    
    elif call.data == "new_article":
        markup = types.InlineKeyboardMarkup()
        btn_wb = types.InlineKeyboardButton("Wildberries", callback_data='platform_wb')
        btn_oz = types.InlineKeyboardButton("Ozon", callback_data='platform_oz')
        markup.add(btn_wb, btn_oz)
        bot.send_message(call.message.chat.id, "Выберите площадку:", reply_markup=markup)
    
    elif call.data == 'platform_wb':
        user_states[user_id] = {'state': 'waiting_article', 'platform': 'wb'}
        bot.send_message(call.message.chat.id, "Введите артикул товара с Wildberries:")
    
    elif call.data == 'platform_oz':
        user_states[user_id] = {'state': 'waiting_article', 'platform': 'oz'}
        bot.send_message(call.message.chat.id, "Введите артикул (SKU) товара с Ozon:")
    
    elif call.data == "my_articles":
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT article, platform, waiting_price, current_price, product_name, image_url FROM articles WHERE user_id = ?", 
                       (user_id,))
        articles = cursor.fetchall()
        conn.close()
        
        if not articles:
            bot.send_message(call.message.chat.id, "У вас нет отслеживаемых артикулов.")
            return
        
        for art in articles:
            article, platform, waiting_price, current_price, name, image_url = art
            platform_name = "Wildberries" if platform == "wb" else "Ozon"
            
            message = (f"🏷️ *{name if name else 'Без названия'}*\n"
                       f"🔢 Артикул: `{article}` ({platform_name})\n"
                       f"💰 Текущая цена: *{current_price if current_price else '?'}₽*\n"
                       f"🎯 Целевая цена: *{waiting_price}₽*")
            
            try:
                if image_url:
                    bot.send_photo(user_id, image_url, caption=message, parse_mode='Markdown')
                else:
                    bot.send_message(user_id, message, parse_mode='Markdown')
            except Exception as e:
                logger.error(f"Ошибка отправки фото: {e}")
                bot.send_message(user_id, message, parse_mode='Markdown')
    
    elif call.data == "set_interval":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("30 минут", callback_data="interval_1800"),
            types.InlineKeyboardButton("1 час", callback_data="interval_3600"),
            types.InlineKeyboardButton("3 часа", callback_data="interval_10800"),
            types.InlineKeyboardButton("6 часов", callback_data="interval_21600"),
            types.InlineKeyboardButton("12 часов", callback_data="interval_43200"),
            types.InlineKeyboardButton("24 часа", callback_data="interval_86400")
        )
        bot.send_message(call.message.chat.id, "Выберите интервал проверки цен:", reply_markup=markup)
    
    elif call.data.startswith("interval_"):
        interval = int(call.data.split("_")[1])
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE articles SET time_rate = ? WHERE user_id = ?", 
                      (interval, user_id))
        conn.commit()
        conn.close()
        
        hours = interval // 3600
        bot.send_message(call.message.chat.id, f"Интервал проверки установлен на {hours} часов.")

@bot.message_handler(func=lambda message: True)
def handle_messages(message):
    user_id = message.from_user.id
    
    if user_id in user_states and user_states[user_id]['state'] == 'waiting_article':
        try:
            article = message.text.strip()
            platform = user_states[user_id]['platform']
            
            # Парсим данные о товаре
            if platform == 'wb':
                data = parse_wildberries(article)
            else:
                data = parse_ozon_combined(article)
                
            if not data or data.get('price') is None:
                bot.send_message(message.chat.id, "Не удалось получить данные о товаре. Проверьте артикул и повторите попытку.")
                return
                
            user_states[user_id] = {
                'state': 'waiting_price', 
                'article': article,
                'platform': platform,
                'current_data': data
            }
            
            price_msg = f"Текущая цена: {data['price']}₽\n\n" if data.get('price') else ""
            bot.send_message(
                message.chat.id, 
                f"{price_msg}Введите желаемую цену (при падении ниже этой цены я вам сообщу):"
            )
            
        except Exception as e:
            logger.error(f"Ошибка обработки артикула: {e}")
            bot.send_message(message.chat.id, "Произошла ошибка. Попробуйте еще раз.")
    
    elif user_id in user_states and user_states[user_id]['state'] == 'waiting_price':
        try:
            price = float(message.text.replace(',', '.'))
            article = user_states[user_id]['article']
            platform = user_states[user_id]['platform']
            data = user_states[user_id]['current_data']
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO articles 
                (user_id, article, platform, waiting_price, current_price, product_name, image_url) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, 
                article, 
                platform, 
                price, 
                data.get('price'), 
                data.get('name'), 
                data.get('image_url')
            ))
            
            conn.commit()
            conn.close()
            
            del user_states[user_id]
            
            # Формируем сообщение с данными о товаре
            message_text = (f"✅ Товар добавлен для отслеживания!\n\n"
                            f"🏷️ *{data.get('name', 'Без названия')}*\n"
                            f"🔢 Артикул: `{article}`\n"
                            f"🏢 Площадка: {'Wildberries' if platform == 'wb' else 'Ozon'}\n"
                            f"💰 Текущая цена: *{data.get('price', '?')}₽*\n"
                            f"🎯 Ждущая цена: *{price}₽*")
            
            try:
                if data.get('image_url'):
                    bot.send_photo(user_id, data['image_url'], caption=message_text, parse_mode='Markdown')
                else:
                    bot.send_message(user_id, message_text, parse_mode='Markdown')
            except Exception as e:
                logger.error(f"Ошибка отправки сообщения: {e}")
                bot.send_message(user_id, message_text, parse_mode='Markdown')
                
        except ValueError:
            bot.send_message(message.chat.id, "Цена должна быть числом. Попробуйте еще раз.")
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")
            bot.send_message(message.chat.id, "Произошла ошибка при сохранении. Попробуйте позже.")

if __name__ == '__main__':
    logger.info("Бот запущен")
    bot.polling(none_stop=True) 

