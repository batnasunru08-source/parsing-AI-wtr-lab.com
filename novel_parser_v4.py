"""
Парсер wtr-lab.com v4 — обход Security Check
- Клик по кнопке Next вместо прямого перехода по URL
- Скроллинг страницы как человек
- Случайные паузы
- Пауза и ожидание если снова появился Security Check

Установка:
    pip install DrissionPage beautifulsoup4
"""

import time
import random
import re
from pathlib import Path

try:
    from DrissionPage import ChromiumPage, ChromiumOptions
except ImportError:
    print("❌ pip install DrissionPage"); input(); exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ pip install beautifulsoup4"); input(); exit(1)

# ============================================================
# ⚙️ НАСТРОЙКИ — меняйте только этот блок
# ============================================================

# Вставьте URL первой главы, которую хотите скачать:
# Пример: "https://wtr-lab.com/en/novel/11815/some-novel/chapter-1?service=web"
CHAPTER_URL = "https://wtr-lab.com/en/novel/11815/in-the-ice-age-apocalypse-i-hoarded-billions-of-supplies/chapter-400?service=web"

START_CHAPTER = 0     # 0 = взять из URL выше; или укажите номер вручную, например 50
MAX_CHAPTERS  = 9999  # максимальный номер последней главы (можно оставить с запасом)
OUTPUT_FILE   = ""    # имя файла; если пусто — создастся автоматически из названия книги

# Паузы между главами (секунды) — случайный диапазон
DELAY_MIN = 4
DELAY_MAX = 9

# ============================================================
# 🛠️ ПАРСИНГ
# ============================================================
def fix_spans(container) -> None:
    """Добавляет пробелы вокруг span-оберток (имена, термины)
    чтобы текст не сливался: "тело Чжан И." вместо "телоЧжан И."
    """
    for span in container.find_all("span"):
        # Пробел перед span
        if span.previous_sibling and isinstance(span.previous_sibling, str):
            if not span.previous_sibling.endswith(" "):
                span.insert_before(" ")
        # Пробел после span
        if span.next_sibling and isinstance(span.next_sibling, str):
            if not span.next_sibling.startswith(" "):
                span.insert_after(" ")


def extract_text(html: str, chapter_num: int) -> str:
    """Извлекает текст ТОЛЬКО нужной главы по её номеру"""
    soup = BeautifulSoup(html, "html.parser")

    # Ищем контейнер конкретной главы: <div id="chapter-N">
    container = soup.find("div", id=f"chapter-{chapter_num}")
    if not container:
        # Запасной вариант: первый chapter-body на странице
        container = soup.find("div", class_="chapter-body")

    if not container:
        return ""

    # Вставляем пробелы вокруг span-оберток имён и терминов
    fix_spans(container)

    lines = container.find_all("div", class_="wtr-line")
    if lines:
        result = []
        for line in lines:
            t = " ".join(line.get_text(" ", strip=False).split())  # схлопываем лишние пробелы
            if len(t) >= 3:
                result.append(t)
        return "\n".join(result)

    return container.get_text("\n", strip=True)


def extract_chapter_title(html: str, chapter_num: int) -> str:
    soup = BeautifulSoup(html, "html.parser")
    # Ищем заголовок внутри нужного контейнера
    container = soup.find("div", id=f"chapter-{chapter_num}")
    if container:
        t = container.find("h3", class_="chapter-title")
        if t:
            return t.get_text(strip=True)
    # Запасной: первый заголовок на странице
    t = soup.find("h3", class_="chapter-title")
    return t.get_text(strip=True) if t else ""


def is_security_check(html: str) -> bool:
    markers = ["security check required", "complete the security check",
               "unusual reading activity", "open challenge in new page"]
    low = html.lower()
    return any(m in low for m in markers)


def is_content_loaded(html: str) -> bool:
    return "wtr-line" in html or "chapter-body" in html


# ============================================================
# 🤖 ИМИТАЦИЯ ЧЕЛОВЕКА
# ============================================================
def human_scroll(page):
    """Медленный скроллинг страницы вниз, как человек"""
    try:
        # Скроллим несколькими шагами
        steps = random.randint(4, 8)
        page_height = page.run_js("return document.body.scrollHeight")
        step_size = page_height // steps
        
        for i in range(steps):
            scroll_to = step_size * (i + 1)
            page.run_js(f"window.scrollTo({{top: {scroll_to}, behavior: 'smooth'}})")
            time.sleep(random.uniform(0.4, 1.2))
        
        # Небольшая пауза внизу — "читаем"
        time.sleep(random.uniform(1.0, 2.5))
    except Exception:
        pass


def human_pause():
    """Случайная пауза между действиями"""
    t = random.uniform(DELAY_MIN, DELAY_MAX)
    print(f"  ⏸️  Пауза {t:.1f} сек...")
    time.sleep(t)


def click_next_button(page) -> bool:
    """Кликает кнопку Next по тексту"""
    try:
        # Ищем кнопку Next — несколько вариантов селектора
        selectors = [
            "xpath://button[contains(.,'Next') and not(@disabled)]",
            "xpath://button[contains(@class,'btn-outline-dark') and contains(.,'Next')]",
        ]
        for sel in selectors:
            btn = page.ele(sel, timeout=5)
            if btn:
                btn.scroll.to_see()
                time.sleep(random.uniform(0.3, 0.8))
                btn.click()
                return True
    except Exception as e:
        print(f"  ⚠️ Ошибка клика: {e}")
    return False


# ============================================================
# 💾 СОХРАНЕНИЕ
# ============================================================
def save_chapter(num: int, title: str, text: str) -> bool:
    if len(text) < 50:
        return False
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n{'='*25} ГЛАВА {num} {'='*25}\n")
        if title:
            f.write(f"{title}\n\n")
        f.write(f"{text}\n\n")
    print(f"  ✅ Сохранено ({len(text)} симв.)")
    return True


def get_last_saved_chapter() -> int:
    if not Path(OUTPUT_FILE).exists():
        return 0
    content = Path(OUTPUT_FILE).read_text(encoding="utf-8")
    found = re.findall(r"={25} ГЛАВА (\d+) ={25}", content)
    return int(found[-1]) if found else 0


def parse_url(url: str) -> tuple[str, int]:
    """Извлекает базовый URL книги и номер главы из ссылки"""
    import re
    # Убираем query string (?service=web и т.д.)
    clean = url.split("?")[0].rstrip("/")
    # Ищем /chapter-N в конце
    m = re.search(r"(.*)/chapter-(\d+)$", clean)
    if m:
        base = m.group(1)   # всё до /chapter-N
        num  = int(m.group(2))
        return base, num
    # Если номера главы нет — считаем что это базовый URL, глава 1
    return clean, 1


def make_chapter_url(base: str, n: int) -> str:
    return f"{base}/chapter-{n}?service=web"


# ============================================================
# 🚀 ОСНОВНОЙ ЦИКЛ
# ============================================================
def main():
    global OUTPUT_FILE

    # Разбираем URL
    base_url, url_chapter = parse_url(CHAPTER_URL)
    # Название книги из URL для имени файла
    book_slug = base_url.rstrip("/").split("/")[-1]

    # Определяем файл вывода
    if not OUTPUT_FILE:
        OUTPUT_FILE = f"{book_slug}.txt"

    # Определяем стартовую главу
    last = get_last_saved_chapter()
    if START_CHAPTER > 0:
        start = START_CHAPTER
        print(f"📌 Старт с главы #{start} (задано вручную)")
    elif last > 0:
        start = last + 1
        print(f"🔄 Продолжаю с главы #{start} (авто)")
    else:
        start = url_chapter
        print(f"📌 Старт с главы #{start} (из URL)")

    print("🌐 Парсер wtr-lab.com v4 (human-mode)")
    print(f"📚 Книга:  {book_slug}")
    print(f"📁 Файл:   {OUTPUT_FILE}")
    print(f"⏱️  Пауза: {DELAY_MIN}–{DELAY_MAX} сек между главами")
    print("─" * 50)

    opt = ChromiumOptions()
    opt.set_argument("--start-maximized")
    opt.set_argument("--disable-blink-features=AutomationControlled")

    page = ChromiumPage(addr_or_opts=opt)

    print(f"📂 Открываю главу #{start}...")
    page.get(make_chapter_url(base_url, start))
    time.sleep(6)

    chapter = start
    consecutive_fails = 0

    while chapter <= MAX_CHAPTERS:
        print(f"\n📖 === ГЛАВА #{chapter} ===")

        # Ждём загрузки контента
        wait_attempts = 0
        while wait_attempts < 4:
            html = page.html

            # Security Check?
            if is_security_check(html):
                print("  🔒 Security Check! Решите в браузере и нажмите Enter...")
                input("  [Enter после решения капчи] ")
                time.sleep(3)
                html = page.html

            if is_content_loaded(html):
                break

            print(f"  ⏳ Контент не загружен, жду... ({wait_attempts+1}/4)")
            time.sleep(5)
            wait_attempts += 1

        html = page.html

        if not is_content_loaded(html):
            print(f"  ❌ Глава #{chapter} недоступна. URL: {page.url}")
            consecutive_fails += 1
            if consecutive_fails >= 3:
                print("  ❌ 3 глав подряд недоступны. Завершаю.")
                break
            # Пробуем перейти напрямую по URL
            chapter += 1
            page.get(make_chapter_url(base_url, chapter))
            time.sleep(5)
            continue

        consecutive_fails = 0

        # Извлекаем и сохраняем
        text  = extract_text(html, chapter)
        title = extract_chapter_title(html, chapter)
        if title:
            print(f"  📌 {title}")

        if text:
            save_chapter(chapter, title, text)
        else:
            print("  ⚠️ Текст пустой")

        if chapter >= MAX_CHAPTERS:
            print("✅ Все главы собраны!")
            break

        # Скроллим страницу как человек
        human_scroll(page)

        # Кликаем Next
        print(f"  ➡️ Кликаю Next...")
        clicked = click_next_button(page)

        if not clicked:
            print("  ⚠️ Кнопка Next не найдена — перехожу по URL")
            chapter += 1
            page.get(make_chapter_url(base_url, chapter))
            time.sleep(5)
            continue

        # Ждём загрузки следующей страницы
        human_pause()
        chapter += 1

    page.quit()
    total = get_last_saved_chapter()
    print(f"\n✨ Готово! Сохранено глав: {total}")
    print(f"📄 Файл: {OUTPUT_FILE}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⚠️ Остановлено. Запустите снова — продолжу с места остановки.")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        input("\nНажмите Enter для выхода...")
