/**
 * Drought → Google Таблицы. Код для Apps Script (Расширения → Apps Script в вашей таблице).
 *
 * 1. Вставьте этот код, сохраните.
 * 2. «Начать развёртывание» → «Новое развёртывание» → тип «Веб-приложение»; «Запуск от имени»: я;
 *    «У кого есть доступ»: все (адрес знает только ваша программа). Скопируйте адрес …/exec.
 * 3. В программе Drought: «Автоматизация» → «Google Таблицы» → вставьте адрес, выберите «сводка раз в день» или
 *    «каждые 10 минут», включите интеграцию.
 *
 * Программа присылает POST JSON: {"type": "daily" | "readings", "app": "Drought", "rows": [[...], ...]}
 * Столбцы строки: время, датчик, id, температура, влажность воздуха, влажность почвы (0–1000), EC, pH, N, P, K, статус.
 */
const HEADER = ["Время", "Датчик", "ID", "Температура, °C", "Влажность воздуха, %", "Влажность почвы (0–1000)",
                "EC, дСм/м", "pH", "N", "P", "K", "Статус"];

function doPost(e) {
  const data = JSON.parse(e.postData.contents);
  if (data.app !== "Drought" || !Array.isArray(data.rows)) {
    return ContentService.createTextOutput(JSON.stringify({ok: false})).setMimeType(ContentService.MimeType.JSON);
  }
  const book = SpreadsheetApp.getActiveSpreadsheet();
  const name = data.type === "daily" ? "Сводка по дням" : "Показания";
  const sheet = book.getSheetByName(name) || book.insertSheet(name);
  if (sheet.getLastRow() === 0) sheet.appendRow(HEADER);
  data.rows.slice(0, 500).forEach(function (row) { sheet.appendRow(row); });
  return ContentService.createTextOutput(JSON.stringify({ok: true, rows: data.rows.length}))
    .setMimeType(ContentService.MimeType.JSON);
}
