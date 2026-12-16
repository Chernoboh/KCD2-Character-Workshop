WORDS = {'Игровые имена и наряды → Blender. Файлы игры не изменяются.': 'Game characters and outfits → Blender. Game files stay untouched.', 'Имя / Soul ID': 'Name / Soul ID', 'Найти': 'Search', 'Имя в игре': 'In-game name', 'Сборка': 'Availability', 'Наряд': 'Outfit', 'Введи имя или роль, например «горожанка», «стражник» или «торговец».': 'Enter a name or role, such as townswoman, guard, or merchant.', 'Папка игры': 'Game folder', 'Папка результатов': 'Output folder', 'Выбрать': 'Browse', 'Сделать превью после сборки': 'Render previews after export', 'Проверить комплект': 'Inspect outfit', 'Собрать .blend': 'Export .blend', 'Открыть результат': 'Open output', 'Варианты внешности…': 'Appearance variants…', 'Библиотеки ассетов…': 'Asset libraries…', 'Готово к поиску': 'Ready to search', 'Программы Windows': 'Windows executables', 'Укажи папку игры.': 'Select the game folder.', 'В выбранной папке нет каталога Data.': 'The selected folder has no Data directory.', 'Читаю каталог игры…': 'Reading game catalogue…', 'Ищу…': 'Searching…', 'Основной': 'Default', 'Вариант пресета': 'Related preset', 'Из игрового набора': 'From the game pool', 'Повседневный': 'Everyday', 'Свадебный': 'Wedding', 'Ручной выбор пресета…': 'Enter a preset ID…', 'Выбери вариант наряда. Наряд из сохранения или квеста не определяется.': 'Choose an outfit. Save and quest outfits are not inferred.', 'Не удалось получить подтверждённые варианты внешности из игровых правил. Сейв и квест не угадываются.': 'No confirmed appearance was found in the rules. Save and quest appearances are not inferred.', 'Нет подтверждённого штатного наряда. Можно указать точный пресет вручную.': 'No confirmed default outfit. You can enter an exact preset ID manually.', 'У облика есть варианты, но подходящий инвентарь нельзя вывести из доступных правил.': 'Appearance variants exist, but no matching wardrobe can be inferred.', 'Точный облик генерирует игра. Выбери наряд и нажми «Варианты внешности…».': 'The game generates the appearance. Choose an outfit and click Appearance variants.', 'Нужно явно выбрать детали внешности': 'Appearance components must be selected', 'Выбери все обязательные детали.': 'Select all required components.', 'Внешность выбрана, это один из вариантов, а не облик из сейва': 'Variant selected. This is not a save-specific appearance.', 'Варианты внешности': 'Appearance variants', 'Это выбор из игровых ресурсов, а не внешность из сохранения.': 'Choose game assets, not an appearance from a save.', 'Голова': 'Head', 'Волосы': 'Hair', 'Тело': 'Body', 'Борода': 'Beard', 'Нижняя одежда': 'Underwear', 'Применить': 'Apply', 'Сначала собери персонажа.': 'Export a character first.', 'Папка игры изменилась. Выполни поиск ещё раз.': 'Game folder changed. Search again.', 'Сначала выбери варианты внешности.': 'Choose appearance variants first.', 'Выбери наряд в списке.': 'Choose an outfit from the list.', 'Точный пресет': 'Exact preset', 'Введи ID пресета одежды из игры:': 'Enter the in-game clothing preset ID:', 'Для сборки нужны Blender, конвертер и выходная папка.': 'Export requires Blender, the converter, and an output folder.', 'Проверяю комплект…': 'Inspecting outfit…', 'Собираю .blend…': 'Exporting .blend…', 'Есть статическая голова': 'Fixed head available', 'Нужен выбор варианта': 'Variant selection needed', 'Не поддержан': 'Unsupported', 'Совпадений нет. Попробуй другое имя или Soul ID.': 'No results. Try another name or Soul ID.', 'Выбери персонажа из списка. Soul ID различает одноимённых NPC.': 'Choose a character. Soul IDs distinguish duplicate names.', 'Выбери персонажа из списка. Soul ID различает одноимённые записи.': 'Choose a character. Soul IDs distinguish duplicate names.', 'Готово': 'Done', 'Не завершено. Причина в журнале выше.': 'Not completed. See the log above.', 'Ошибка. Причина в журнале выше.': 'Error. See the log above.', 'Проверка установки…': 'Check setup…', 'Проверяю установку…': 'Checking setup…', 'Установка проверена': 'Setup check complete', 'Игра': 'Game', 'Найдено': 'Found', 'Не найдено': 'Not found', 'Неверная версия или файл': 'Incorrect version or file', 'Blender 4.5 LTS не подтверждён': 'Blender 4.5 LTS could not be verified', 'Укажи файлы в основном окне и повтори проверку.': 'Set the paths in the main window and check again.', 'Закрыть': 'Close', 'Ошибка каталога: ': 'Catalogue error: ', 'Недоступный вариант: ': 'Unavailable variant: ', 'Деталей: ': 'Parts: ', 'Примечание: ': 'Note: ', 'Примечание: собран выбранный вариант, а не облик из сохранения.': 'Note: exported the selected variant, not a save-specific appearance.', 'Найдено: {total}': 'Found: {total}', 'Показано {visible} из {total}. Уточни имя.': 'Showing {visible} of {total}. Refine the name.', 'горожанка': 'townswoman', 'горожанин': 'townsman', 'стражник': 'guard', 'торговец': 'merchant', 'нищенка': 'beggar'}
from functools import lru_cache
import json
from pathlib import Path

LANGUAGES={
    "ru":"Русский", "en":"English", "de":"Deutsch", "fr":"Français",
    "es":"Español", "it":"Italiano", "pt":"Português", "pl":"Polski",
    "cs":"Čeština", "uk":"Українська", "ja":"日本語",
    "zh-cn":"简体中文", "zh-tw":"繁體中文", "ko":"한국어",
}
GAME_LANG={
    "ru":"Russian","en":"English","de":"German","fr":"French","es":"Spanish","it":"Italian",
    "pt":"Portuguese","pl":"Polish","cs":"Czech","uk":"Ukrainian","ja":"Japanese",
    "zh-cn":"Chineses","zh-tw":"Chineset","ko":"Korean",
}
CHROME={
    "Theme":"Тема","Light":"Светлая","Dark":"Тёмная","Character export":"Экспорт персонажа",
    "Export log":"Журнал экспорта","Workspace":"Рабочая папка","Desktop Workshop":"Рабочая станция",
    "Asset library":"Библиотека ассетов","Results":"Результаты","Language":"Язык",
}
@lru_cache(maxsize=24)
def translations(lang):
    if lang not in LANGUAGES or lang in ("ru","en"):
        return {}
    try:
        table=json.loads((Path(__file__).parent/"locales"/(lang+".json")).read_text(encoding="utf-8-sig"))
        return table if isinstance(table,dict) else {}
    except (OSError,ValueError):
        return {}

def translate(lang,value):
    if lang=="ru":return CHROME.get(value,value)
    base=WORDS.get(value,value)
    return translations(lang).get(base,base)

def verify_setup(paths):
    import hashlib,re,subprocess,sys
    from pathlib import Path
    from workshop import PIN, external_run
    results=[]
    for key,label in (("game","Игра"),("blender","Blender 4.5"),("converter","Cryengine Converter")):
        raw=paths.get(key,"")
        path=Path(raw).expanduser() if raw else None
        status="Не найдено"
        try:
            if key=="game" and path:
                data=path if path.name.casefold()=="data" else path/"Data"
                if data.is_dir() and any(data.glob("*.pak")):
                    status="Найдено"
            elif key=="blender" and path and path.is_file():
                status="Blender 4.5 LTS не подтверждён"
                r=external_run([str(path.resolve()),"--version"],capture_output=True,timeout=12,
                                 encoding="utf-8",errors="replace",creationflags=0x08000000 if sys.platform=="win32" else 0)
                if r.returncode==0 and re.search(r"^Blender 4\.5(?:\.|\s)",r.stdout,re.M):
                    status="Найдено"
            elif key=="converter" and path and path.is_file():
                status="Неверная версия или файл"
                with path.open("rb") as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()==PIN:
                        status="Найдено"
        except (OSError,ValueError,subprocess.TimeoutExpired):
            pass
        results.append((label,status,raw))
    return results

WORDS.update({'Библиотеки ассетов': 'Asset libraries', 'KCD2 Character Workshop | Библиотеки ассетов|KCD2 Character Workshop ': ' Asset libraries', 'Выбери набор': 'Choose a library', 'По одному .blend на вариант. Без рендеров. Игра остаётся нетронутой.': 'One .blend per variant. No preview renders. Game files stay untouched.', 'Набор': 'Library', 'Что выгрузить': 'What to export', 'Поиск по названию или ID': 'Search by name or ID', 'Проверить список': 'Check selection', 'Выгрузить набор': 'Export library', 'Открыть результат': 'Open output', 'Экспорт ещё выполняется. Дождись завершения.': 'Export is still running. Wait until it finishes.', 'Укажи папку игры в основном окне.': 'Choose the game folder in the main window.', 'Укажи Blender и конвертер в основном окне.': 'Set Blender and the converter in the main window.', 'Читаю игровые таблицы…': 'Reading game tables…', 'Собираю библиотеку…': 'Exporting library…', 'Готово': 'Done', 'Готово частично: проверь отчёт Library.csv': 'Partial export. Check Library.csv.', 'Ошибка: причина в журнале выше': 'Error. See the log above.', 'Показаны первые 180. Экспорт охватит все совпадения.': 'Showing the first 180. Export includes all matches.', 'Пустое поле выгружает весь выбранный набор.': 'Leave blank to export the entire selection.', 'KCD2 Character Workshop | Библиотеки ассетов': 'KCD2 Character Workshop | Asset libraries', 'Женские головы': 'Female heads', 'Мужские головы': 'Male heads', 'Женские причёски': 'Female hairstyles', 'Мужские причёски': 'Male hairstyles', 'Женские тела': 'Female bodies', 'Мужские тела': 'Male bodies', 'Вся женская одежда': 'All female clothing', 'Женская одежда без обуви и аксессуаров': 'Female garments (no shoes or accessories)', 'Женская обувь': 'Female footwear', 'Женские аксессуары': 'Female accessories', 'Все варианты': 'All variants', 'Для генерации NPC': 'NPC generation pool', 'Вне базового набора': 'Outside the generation pool', 'Позиций: {count} · Неразрешённые исходники во всём наборе: {excluded}': 'Entries: {count} · Unresolved sources across this library: {excluded}', ' · общий игровой набор': ' · NPC generation pool', ' · вариантов этого меша: {count}': ' · variants of this mesh: {count}', '{matched} из {total}': '{matched} of {total}'})

_SETUP_RU = {
    "Downloading the official converter…":"Скачиваю официальный конвертер…",
    "Converter download failed. Use Check setup to retry, or select the official portable executable.":
        "Не удалось скачать конвертер. Повтори проверку установки или укажи официальный портативный EXE.",
}

_translate_previous = translate
def translate(lang,value):
    if lang == "ru" and value in _SETUP_RU:
        return _SETUP_RU[value]
    return _translate_previous(lang,value)
