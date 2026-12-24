# Пушок — сайт-визитка сети зоомагазинов

Опубликованная версия сайта: **https://tvinpark.github.io/pushok-landing/**

Сайт-визитка для сети зоомагазинов «Пушок» (Юрюзань, Сатка, Усть-Катав): первый экран с живым уголком,
причины зайти в магазин, три адреса с маршрутами и телефонами, акции и приглашение зайти офлайн.

## Структура

- `dist/index.html`, `dist/styles.css` — готовая страница и стили.
- `dist/assets/` — логотип-лапа, фотографии и локальные шрифты.
- `dist/.nojekyll` — отключает обработку Jekyll на GitHub Pages.

Публикация идёт из ветки `gh-pages`, собранной из папки `dist`.

## Обновление

```powershell
git add -A
git commit -m "Update landing"
git push origin main
git subtree push --prefix dist origin gh-pages
```
