# Пушок — сайт-визитка сети зоомагазинов

Опубликованная версия сайта: **https://pyshok.ru/** (домен на reg.ru, DNS-записи указывают на GitHub Pages; резервный адрес — https://tvinpark.github.io/pushok-landing/)

Сайт-визитка для сети зоомагазинов «Пушок» (Юрюзань, Сатка, Усть-Катав): первый экран с живым уголком,
причины зайти в магазин, три адреса с маршрутами и общим графиком 10:00–20:00, полноэкранные чек-листы
для питомцев со скидкой 10% и живой блок «Цена недели» из сообществ ВКонтакте.

## Структура

- `dist/index.html`, `dist/styles.css`, `dist/app.js` — готовая страница, стили и сценарии.
- `dist/assets/` — логотип-лапа, фотографии, локальные шрифты и чек-листы (`assets/checklists/`).
- `dist/yuryuzan/`, `dist/satka/`, `dist/ust-katav/` — городские страницы магазинов с уникальными текстами и разметкой Schema.org `PetStore` (ссылки на них есть в карточках магазинов на главной).
- `dist/sitemap.xml`, `dist/robots.txt` — карта сайта (главная и три городские страницы) и правила для роботов.
- `dist/promo/` — автоматически обновляемые данные «Цены недели» (`price-of-week.js`) и фото акций.
- `tools/update_price_of_week.py` — сборщик «Цены недели» из публичных виджетов ВКонтакте.
- `.github/workflows/deploy.yml` — публикация `dist/` на GitHub Pages.
- `.github/workflows/update-price-of-week.yml` — обновление «Цены недели» каждые 2 часа.
- `dist/.nojekyll` — отключает обработку Jekyll на GitHub Pages.

## Как публикуется

GitHub Pages собирается из папки `dist` через GitHub Actions: любой push в `main`, меняющий `dist/`,
запускает `deploy.yml`. Ветка `gh-pages` больше не используется.

## «Цена недели» из ВКонтакте

Блок «Цена недели» показывает свежий пост «Цена недели» для каждого города:
Юрюзань (`vk.com/zoopyshok`), Сатка (`vk.com/pyshoksatka`), Усть-Катав (`vk.com/zoopyshokuk`).

- `update-price-of-week.yml` запускается каждые 2 часа и вручную (Actions → Update price of the week from VK → Run workflow).
- Скрипт `tools/update_price_of_week.py` читает публичный виджет сообщества (токен не нужен), находит
  самый свежий подходящий пост, скачивает до трёх фото в WebP и перезаписывает `dist/promo/price-of-week.js`.
- Если изменений нет, коммит не создаётся. Если пост обновился, workflow коммитит `dist/promo`
  в `main` и запускает `deploy.yml`.
- Если ВКонтакте временно недоступен, для города сохраняются прежние данные.

Проверить локально:

```powershell
python -m pip install pillow
python tools/update_price_of_week.py --out dist/promo
```

## Обновление сайта вручную

```powershell
git add -A
git commit -m "Update landing"
git push origin main
```

После push автоматически запускается деплой; прогресс виден в Actions → Deploy site to GitHub Pages.

## Кэш

GitHub Pages отдаёт файлы с `Cache-Control: max-age=600` (10 минут). Чтобы у вернувшихся посетителей
не смешивались старый HTML и новый CSS/JS, при изменении `styles.css` или `app.js` увеличивайте номер
`?v=` в ссылках внутри `dist/index.html` (сейчас `styles.css?v=14`, `app.js?v=12`).
